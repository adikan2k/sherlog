"""The v3 case templates (D-091), on the toy shop narrowed to one hand column (region), with
channel and is_late as the two cause columns. A cause column is never on the hand list, so
B1+ on the hand list cannot see a drop planted in one."""

import random
import shutil
from datetime import date

import duckdb
import pytest
import yaml

from agent import paths
from agent.config import load_config
from agent.context import open_context
from agent.period import Period
from agent.profile import shortlist
from agent.record import Alert
from evals import phrases
from evals.cli import SPLITS, open_case_keys
from evals.generate import SEALED, generate_cases
from evals.recipes import Case, Labels, WherePair, load_eval_config, save_case
from evals.simulate import build_context
from evals.templates import TEMPLATES
from evals.templates.base import DrawEnv, DrawError, simple_weeks
from tests.test_generate import workspace
from tests.test_templates import EVAL, OWNERS
from tests.test_templates_v2 import TOY_BANK
from tests.toy import TOY_DIR, WEEK25

V3 = ["new_column", "new_column_note", "hand_column", "decoy_column_note", "quiet_week"]
CAUSE = ["channel", "is_late"]
EVAL3 = EVAL.model_copy(update={"v3_cause_columns": CAUSE})
OWNERS3 = {**OWNERS, "dimensions": {**OWNERS["dimensions"], "is_late": "ops-quality"}}
BANK3 = {
    **TOY_BANK,
    "messy": {**TOY_BANK["messy"], "is_late": {"0": ["the on-time lot"], "1": ["the slowpokes"]}},
}


@pytest.fixture
def narrow(toy_config):
    """The toy shop whose metrics may be cut by region alone: the hand list."""
    metrics = {
        n: m.model_copy(update={"dimensions": ["region"]}) for n, m in toy_config.metrics.items()
    }
    return toy_config.model_copy(update={"metrics": metrics})


@pytest.fixture
def bank(monkeypatch):
    monkeypatch.setattr(phrases, "_messy_bank", lambda dataset: BANK3)


def env3(config, con, seed="t", eval_config=EVAL3) -> DrawEnv:
    return DrawEnv(
        config=config,
        eval_config=eval_config,
        owners=OWNERS3,
        base_con=con,
        rng=random.Random(seed),
        weeks=lambda metric: simple_weeks(config, eval_config),
    )


def _draw(name, config, con, seeds=range(30), eval_config=EVAL3):
    """The first seed whose draw makes a case, drawn twice to show the seed decides it."""
    for s in seeds:
        try:
            first = TEMPLATES[name].draw(env3(config, con, f"{name}:{s}", eval_config))
        except DrawError:
            continue
        assert TEMPLATES[name].draw(env3(config, con, f"{name}:{s}", eval_config)) == first
        return first
    raise AssertionError(f"{name}: no seed drew a case")


def _plant(name, params, config, toy_db, tmp_path, metric="sales"):
    """Apply a template to a copy; build its context; verify on it and on the untouched data."""
    template, alert = TEMPLATES[name], Alert(metric=metric, week_start=WEEK25)
    copy = tmp_path / "case.duckdb"
    shutil.copy(toy_db, copy)
    with duckdb.connect(str(toy_db), read_only=True) as base, duckdb.connect(str(copy)) as con:
        e = env3(config, base)
        applied = template.apply(con, alert, params, e)
        build_context(
            con,
            config,
            TOY_DIR / "context",
            tmp_path / "ctx",
            seed=1,
            extra_changes=applied.extra_changes,
        )
        planted = template.verify(con, base, alert, params, e)
        untouched = template.verify(base, base, alert, params, e)
    return applied, planted, untouched, copy


def _check(name, params, db, config, tmp_path) -> bool:
    with open_context(db, config, tmp_path / "ctx") as ctx:
        return TEMPLATES[name].check(ctx, Alert(metric="sales", week_start=WEEK25), params)


def test_the_v3_templates_and_splits_are_registered():
    assert set(V3) <= set(TEMPLATES)
    assert "v3" in SEALED and "v3_shakeout" not in SEALED
    assert {"v3_shakeout", "v3"} <= set(SPLITS)


@pytest.mark.parametrize("name", ["new_column", "new_column_note", "decoy_column_note"])
def test_a_new_column_case_is_planted_in_a_cause_column_never_a_hand_one(
    name, narrow, toy_db, bank
):
    with duckdb.connect(str(toy_db), read_only=True) as base:
        alert, params = _draw(name, narrow, base)
    assert params["dimension"] in CAUSE
    assert params["dimension"] not in narrow.metrics[alert.metric].dimensions
    if name == "new_column":
        assert "note" not in params
    else:
        pair = params["decoy"] if name == "decoy_column_note" else params
        words = BANK3["messy"][pair["dimension"]][pair["segment"]][0]
        assert words in params["note"]["text"]


def test_a_decoy_is_another_cause_column_with_another_owner(narrow, toy_db, bank):
    with duckdb.connect(str(toy_db), read_only=True) as base:
        _, params = _draw("decoy_column_note", narrow, base)
    owners = OWNERS3["dimensions"]
    assert params["decoy"]["dimension"] in CAUSE
    assert params["decoy"]["dimension"] != params["dimension"]
    assert owners[params["decoy"]["dimension"]] != owners[params["dimension"]]


def test_hand_column_and_quiet_week_draw_from_the_hand_list(narrow, toy_db, bank):
    with duckdb.connect(str(toy_db), read_only=True) as base:
        _, hand = _draw("hand_column", narrow, base)
        _, quiet = _draw("quiet_week", narrow, base)
    assert hand["dimension"] == "region"
    assert quiet["named"]["dimension"] == "region" and "note" in quiet


def test_a_cause_column_off_the_shortlist_is_refused(narrow, toy_db):  # Review Focus 4
    constant = EVAL.model_copy(update={"v3_cause_columns": ["amount"]})  # one value: dropped
    with duckdb.connect(str(toy_db), read_only=True) as base:
        for s in range(5):
            with pytest.raises(DrawError, match="shortlist"):
                TEMPLATES["new_column"].draw(env3(narrow, base, f"s{s}", constant))


def test_new_column_plants_a_drop_owned_by_the_cause_columns_team(narrow, toy_db, tmp_path):
    params = {"dimension": "channel", "segment": "web", "fraction": 0.5}
    applied, planted, untouched, _ = _plant("new_column", params, narrow, toy_db, tmp_path)
    assert planted and not untouched
    assert applied.labels.cause_type == "internal_business_change"
    assert applied.labels.where == [WherePair(dimension="channel", segment="web")]
    assert applied.labels.owner == ["digital"] and applied.extra_changes == []


def test_hand_column_labels_correlated_segments_across_the_cause_columns_too(
    narrow, toy_db, tmp_path
):
    params = {"dimension": "region", "segment": "north", "fraction": 0.6}
    applied, planted, _, _ = _plant("hand_column", params, narrow, toy_db, tmp_path)
    assert planted and applied.labels.owner == ["regional-sales"]
    assert {p.dimension for p in applied.labels.correlated} <= {"channel", "is_late"}
    assert applied.labels.correlated  # the majority value of is_late holds most removed sales


def test_decoy_column_note_is_checked_on_every_cause_column(narrow, toy_db, tmp_path):
    note = {"text": "hi. paused ads for the slowpokes the other day", "days_before": 2}
    params = {
        "dimension": "channel",
        "segment": "web",
        "fraction": 0.5,
        "decoy": {"dimension": "is_late", "segment": "1"},
        "note": note,
        "cause_columns": CAUSE,
    }
    applied, planted, _, db = _plant("decoy_column_note", params, narrow, toy_db, tmp_path)
    assert planted
    assert applied.labels.where == [WherePair(dimension="channel", segment="web")]
    assert applied.labels.decoy == [WherePair(dimension="is_late", segment="1")]
    (entry,) = applied.extra_changes
    assert entry["summary"] == note["text"]
    # is_late is on no hand list, yet the check scans it: a web drop takes late sales with it
    assert not _check("decoy_column_note", params, db, narrow, tmp_path)
    # untouched data: nothing moved, so putting the decoy back "explains" the absent move and
    # D-092's stricter check (v2.check_decoy) refuses it; v3 was generated before, unchanged
    assert not _check("decoy_column_note", params, toy_db, narrow, tmp_path)


def test_quiet_week_is_no_real_change(narrow, toy_db, tmp_path):
    note = {"text": "hi. HUGE relaunch for the nordic crew the other day", "days_before": 1}
    params = {"named": {"dimension": "region", "segment": "north"}, "note": note}
    applied, planted, _, _ = _plant("quiet_week", params, narrow, toy_db, tmp_path)
    assert planted and applied.labels.cause_type == "no_real_change"
    assert applied.labels.owner == []


def test_the_generator_builds_every_v3_template(narrow, toy_db, tmp_path, bank):
    context = tmp_path / "context_src"  # the toy's context, its owners naming is_late
    shutil.copytree(TOY_DIR / "context", context)
    (context / "owners.yaml").write_text(yaml.safe_dump(OWNERS3), encoding="utf-8")
    ws = workspace(narrow, toy_db, tmp_path, eval_config=EVAL3)
    ws.owners, ws.context_src = OWNERS3, context
    plan = [(name, 1) for name in V3]
    cases = generate_cases("v3_shakeout", 3, plan, ws)
    assert [c.template for c in cases] == [name for name, _ in plan]
    assert all(c.split == "v3_shakeout" for c in cases)


def test_v3_shakeout_cases_are_open_keys(tmp_path):
    case = Case(
        id="v3_shakeout-001",
        dataset="toy",
        split="v3_shakeout",
        template="new_column",
        seed="s",
        alert=Alert(metric="sales", week_start=WEEK25),
        params={"dimension": "channel", "segment": "web", "fraction": 0.5},
        labels=Labels(cause_type="internal_business_change", owner=["digital"], why="unknown"),
    )
    save_case(case, tmp_path / "v3_shakeout" / "v3_shakeout-001.yaml")
    assert len(open_case_keys(tmp_path, "toy")) == 1


@pytest.mark.skipif(not paths.base_db("olist_wide").is_file(), reason="no olist_wide base here")
def test_every_cause_column_is_on_the_real_shortlist():  # Review Focus 4
    config = load_config(paths.dataset_dir("olist_wide"))
    eval_config = load_eval_config(paths.repo_root() / "evals/datasets/olist_wide.yaml")
    metric = next(m for m in config.metrics.values() if m.kind != "ratio")
    with duckdb.connect(str(paths.base_db("olist_wide")), read_only=True) as con:
        kept = {p.name for p in shortlist(con, metric, date(2018, 3, 5), Period(config.grain))}
    assert set(eval_config.v3_cause_columns) <= kept
    hand = set(metric.dimensions)
    assert not hand & set(eval_config.v3_cause_columns)
