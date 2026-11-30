"""Each template on the toy shop: it plants what it says, labels it right, and B1 sees it."""

import random
import shutil

import duckdb
import pytest
import yaml

from agent.context import open_context
from agent.record import Alert
from agent.runner import run_b1
from evals.recipes import WherePair, load_eval_config
from evals.simulate import build_context
from evals.templates import TEMPLATES
from evals.templates.base import DrawEnv, DrawError, simple_weeks
from tests.toy import TOY_DIR, WED, WEEK25

EVAL = load_eval_config(TOY_DIR / "eval.yaml")
OWNERS = yaml.safe_load((TOY_DIR / "context" / "owners.yaml").read_text())


def env(config, con, seed="t"):
    return DrawEnv(
        config=config,
        eval_config=EVAL,
        owners=OWNERS,
        base_con=con,
        rng=random.Random(seed),
        weeks=lambda metric: simple_weeks(config, EVAL),
    )


def plant(name, metric, params, toy_config, toy_db, tmp_path):
    """Apply a template to a copy, build its context, verify it, and run B1 on it."""
    template = TEMPLATES[name]
    alert = Alert(metric=metric, week_start=WEEK25)
    copy = tmp_path / "case.duckdb"
    shutil.copy(toy_db, copy)
    with duckdb.connect(str(toy_db), read_only=True) as base, duckdb.connect(str(copy)) as con:
        e = env(toy_config, base)
        applied = template.apply(con, alert, params, e)
        build_context(
            con,
            toy_config,
            TOY_DIR / "context",
            tmp_path / "ctx",
            seed=1,
            extra_changes=applied.extra_changes,
            pipeline_edits=applied.pipeline_edits,
        )
        planted = template.verify(con, base, alert, params, e)
        untouched = template.verify(base, base, alert, params, e)
    with open_context(copy, toy_config, tmp_path / "ctx") as ctx:
        inv = run_b1(alert, ctx)
    return applied, planted, untouched, inv, copy


def count(db, where):
    with duckdb.connect(str(db), read_only=True) as con:
        return con.execute(
            f"SELECT COUNT(*) FROM sales WHERE {where} "
            "AND sold_at >= DATE '2024-06-24' AND sold_at < DATE '2024-07-01'"
        ).fetchone()[0]


def test_all_templates_are_registered():
    assert set(TEMPLATES) == {
        "segment_drop",
        "two_dim_drop",
        "mix_shift",
        "nothing_happened",
        "missing_day",
        "duplicate_load",
        "unit_change",
    }


@pytest.mark.parametrize("name", sorted(TEMPLATES))
def test_every_template_draws_from_its_seed(name, toy_config, toy_db):
    with duckdb.connect(str(toy_db), read_only=True) as base:
        draws = []
        for seed in ("a", "b"):
            try:
                draws.append(TEMPLATES[name].draw(env(toy_config, base, seed)))
            except DrawError:
                draws.append(None)
        again = TEMPLATES[name].draw(env(toy_config, base, "a")) if draws[0] else None
    assert draws[0] == again
    assert any(draws)


def test_two_dim_drop(toy_config, toy_db, tmp_path):
    params = {
        "dimension_a": "region",
        "segment_a": "north",
        "dimension_b": "channel",
        "segment_b": "web",
        "fraction": 0.5,
    }
    applied, planted, untouched, _, copy = plant(
        "two_dim_drop", "sales", params, toy_config, toy_db, tmp_path
    )
    assert count(copy, "region = 'north' AND channel = 'web'") == 22  # half of 44
    assert count(copy, "region = 'north' AND channel = 'app'") == 28  # untouched
    assert count(copy, "region = 'south'") == count(toy_db, "region = 'south'")
    assert applied.labels.where == [
        WherePair(dimension="region", segment="north"),
        WherePair(dimension="channel", segment="web"),
    ]
    assert applied.labels.owner == ["regional-sales", "digital"]
    assert planted and not untouched


def test_mix_shift(toy_config, toy_db, tmp_path):
    # half of south's week, late and on-time alike: 2 late of 42 become 1 of 21
    params = {"dimension": "region", "segments": ["south"], "fraction": 0.5}
    applied, planted, untouched, inv, _ = plant(
        "mix_shift", "late_share", params, toy_config, toy_db, tmp_path
    )
    assert applied.labels.mechanism == "mix" and applied.labels.owner == ["regional-sales"]
    assert planted and not untouched
    assert inv.baseline.status == "moved"
    assert inv.attribution.mechanism == "mix"


def test_missing_day(toy_config, toy_db, tmp_path):
    params = {"target": 0, "day": WED.isoformat()}
    applied, planted, untouched, inv, copy = plant(
        "missing_day", "sales", params, toy_config, toy_db, tmp_path
    )
    assert count(copy, f"CAST(sold_at AS DATE) = DATE '{WED}'") == 0
    assert applied.labels.where_table == "sales" and applied.labels.where_check == "completeness"
    assert applied.extra_changes[0]["id"].startswith("CHG-C")
    assert planted and not untouched
    failed = {c.check for c in inv.checks if not c.passed}
    assert {"completeness", "pipeline_log"} <= failed
    assert inv.classification.cause_type == "pipeline_data_bug"
    assert inv.routing.owners == ["shop-data"]
    assert applied.extra_changes[0]["id"] in inv.routing.reason


def test_duplicate_load(toy_config, toy_db, tmp_path):
    params = {"target": 0, "day": WED.isoformat()}
    applied, planted, untouched, inv, _ = plant(
        "duplicate_load", "sales", params, toy_config, toy_db, tmp_path
    )
    assert planted and not untouched
    assert {c.check for c in inv.checks if not c.passed} == {"duplicates"}
    assert inv.classification.cause_type == "pipeline_data_bug"
    assert applied.labels.why == "duplicate_load"


def test_unit_change(toy_config, toy_db, tmp_path):
    params = {"target": 0, "day": WED.isoformat()}
    applied, planted, untouched, inv, _ = plant(
        "unit_change", "takings", params, toy_config, toy_db, tmp_path
    )
    assert planted and not untouched
    assert {c.check for c in inv.checks if not c.passed} == {"units"}
    assert inv.classification.cause_type == "pipeline_data_bug"
    assert applied.labels.where_check == "units"


def test_nothing_happened(toy_config, toy_db, tmp_path):
    applied, planted, _, inv, _ = plant(
        "nothing_happened", "sales", {}, toy_config, toy_db, tmp_path
    )
    assert applied.labels.cause_type == "no_real_change" and applied.labels.owner == []
    assert planted
    assert inv.classification.cause_type == "no_real_change"


def test_nothing_happened_fails_on_a_changed_copy(toy_config, toy_db, tmp_path):
    copy = tmp_path / "changed.duckdb"
    shutil.copy(toy_db, copy)
    alert = Alert(metric="sales", week_start=WEEK25)
    with duckdb.connect(str(toy_db), read_only=True) as base, duckdb.connect(str(copy)) as con:
        con.execute(f"DELETE FROM sales WHERE CAST(sold_at AS DATE) = DATE '{WED}'")
        assert not TEMPLATES["nothing_happened"].verify(con, base, alert, {}, env(toy_config, base))
