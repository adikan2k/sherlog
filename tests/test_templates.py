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
    # Week 2 added ten more (tests/test_templates_week2.py); the Week-1 seven must remain
    assert set(TEMPLATES) >= {
        "segment_drop",
        "two_dim_drop",
        "mix_shift",
        "nothing_happened",
        "missing_day",
        "duplicate_load",
        "unit_change",
    }


# real_event cases are written by hand and never drawn (D-069); the v2 templates need a
# messy phrase file, which the toy shop lacks: tests/test_templates_v2.py draws them. The v3
# templates also need cause columns off the hand list: tests/test_v3_templates.py draws them
V2 = {"note_picks_segment", "note_explains", "decoy_note", "quiet_loud_note"}
V2 |= {"new_column", "new_column_note", "hand_column", "decoy_column_note", "quiet_week"}


@pytest.mark.parametrize("name", sorted(set(TEMPLATES) - {"real_event"} - V2))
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
    assert applied.extra_changes[0]["summary"] == "Deployed a new loader version"
    assert planted and not untouched
    failed = {c.check for c in inv.checks if not c.passed}
    assert {"completeness", "pipeline_log"} <= failed
    assert inv.classification.cause_type == "pipeline_data_bug"
    assert inv.routing.owners == ["shop-data"]
    # the routing reason quotes the planted entry by its renumbered id
    planted = next(h for h in inv.changes if h.summary == "Deployed a new loader version")
    assert planted.id.startswith("CHG-") and planted.id in inv.routing.reason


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


# --- final review, finding 2: removing facts leaves no orphans --------------------------


def test_removed_facts_leave_no_orphans(tmp_path):
    from agent.config import MetricConfig
    from evals.recipes import FactConfig, OrphanRule
    from evals.templates.base import remove_facts

    db = tmp_path / "o.duckdb"
    with duckdb.connect(str(db)) as con:
        con.execute("CREATE TABLE people (person_id INTEGER, region VARCHAR)")
        con.execute("CREATE TABLE buys (buy_id INTEGER, person_id INTEGER, day DATE)")
        con.execute("CREATE TABLE notes (buy_id INTEGER)")
        con.execute("INSERT INTO people VALUES (1, 'n'), (2, 's')")
        con.execute(
            "INSERT INTO buys VALUES (10, 1, DATE '2024-01-01'), (20, 2, DATE '2024-01-01')"
        )
        con.execute("INSERT INTO notes VALUES (10), (20)")
        con.execute(
            "CREATE VIEW buy_facts AS SELECT b.*, p.region FROM buys b JOIN people p USING (person_id)"
        )
        metric = MetricConfig(
            name="buys",
            version=1,
            valid_from="2024-01-01",
            kind="count",
            source="buy_facts",
            date_column="day",
            numerator="COUNT(*)",
            dimensions=["region"],
            depends_on=[],
        )
        facts = FactConfig(
            key=["buy_id"],
            cascade=["notes", "buys"],
            orphans=[OrphanRule(table="people", key="person_id", parent="buys")],
        )
        remove_facts(con, metric, facts, [(10,)], planted={"region"})
        assert con.execute("SELECT list(person_id) FROM people").fetchone()[0] == [2]
        assert con.execute("SELECT list(buy_id) FROM notes").fetchone()[0] == [20]
