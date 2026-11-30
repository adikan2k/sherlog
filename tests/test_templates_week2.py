"""The Week-2 templates on the toy shop: each builds a case world, passes its own verify,
fails it on untouched data, carries the right labels, and B1+ reaches the right type."""

import random
import shutil

import duckdb
import pytest
import yaml

from agent.config import load_config
from agent.context import open_context
from agent.record import Alert, Pair
from agent.runner import run_b1
from evals.build import materialise
from evals.recipes import load_eval_config
from evals.templates import TEMPLATES
from evals.templates.base import DrawEnv, simple_weeks
from tests.test_recipes import a_case
from tests.toy import TOY_DIR, WED, WEEK25

EVAL = load_eval_config(TOY_DIR / "eval.yaml")
OWNERS = yaml.safe_load((TOY_DIR / "context" / "owners.yaml").read_text())


def plant(name, metric, params, config, base_db, tmp_path):
    alert = Alert(metric=metric, week_start=WEEK25)
    case = a_case(template=name, params=params, alert=alert)
    built, applied = materialise(
        case,
        config,
        EVAL,
        base_db,
        TOY_DIR / "context",
        tmp_path / "built",
        config_src=TOY_DIR,
        dashboards_src=TOY_DIR / "dashboards",
    )
    template = TEMPLATES[name]
    with (
        duckdb.connect(str(base_db), read_only=True) as base,
        duckdb.connect(str(built.db_path), read_only=True) as con,
    ):
        env = DrawEnv(
            config, EVAL, OWNERS, base, random.Random("t"), lambda m: simple_weeks(config, EVAL)
        )
        planted = template.verify(con, base, alert, params, env)
        untouched = template.verify(base, base, alert, params, env)
    with open_context(
        built.db_path, load_config(built.config_dir), built.context_dir, built.dashboards_dir
    ) as ctx:
        inv = run_b1(alert, ctx)
    return applied, planted, untouched, inv


@pytest.fixture
def fractional_db(toy_db, tmp_path):
    """The toy with cents on every amount, so truncation has something to cut."""
    path = tmp_path / "fractional.duckdb"
    shutil.copy(toy_db, path)
    with duckdb.connect(str(path)) as con:
        con.execute("UPDATE sales SET amount = amount + 0.5")
    return path


def test_every_week_2_template_is_registered():
    assert {
        "two_causes",
        "partial_day",
        "timezone_shift",
        "truncation",
        "dropped_filter",
        "double_count_join",
        "wrong_date_column",
        "freight_excluded",
        "counting_rule_changed",
        "currency_changed",
    } <= set(TEMPLATES)


def test_two_causes(toy_config, toy_db, tmp_path):
    drops = [
        {"dimension": "region", "segment": "north", "fraction": 0.5},
        {"dimension": "channel", "segment": "app", "fraction": 0.5},
    ]
    applied, planted, untouched, inv = plant(
        "two_causes", "sales", {"drops": drops}, toy_config, toy_db, tmp_path
    )
    assert applied.labels.where == [
        Pair(dimension="region", segment="north"),
        Pair(dimension="channel", segment="app"),
    ]
    assert applied.labels.owner == ["regional-sales", "digital"]
    assert planted and not untouched
    assert inv.answer.cause_type == "internal_business_change"


@pytest.mark.parametrize(
    ("name", "metric", "check", "why"),
    [
        ("partial_day", "sales", "time_of_day", "partial_load"),
        ("timezone_shift", "sales", "time_of_day", "timezone_shift"),
    ],
)
def test_time_of_day_bugs(name, metric, check, why, toy_config, toy_db, tmp_path):
    params = {"target": 0, "day": WED.isoformat()}
    applied, planted, untouched, inv = plant(name, metric, params, toy_config, toy_db, tmp_path)
    assert (applied.labels.where_check, applied.labels.why) == (check, why)
    assert planted and not untouched
    assert inv.answer.cause_type == "pipeline_data_bug" and inv.answer.object == "sales"


def test_truncation(toy_config, fractional_db, tmp_path):
    params = {"target": 0, "day": WED.isoformat()}
    applied, planted, untouched, inv = plant(
        "truncation", "takings", params, toy_config, fractional_db, tmp_path
    )
    assert applied.labels.where_check == "precision" and applied.labels.why == "truncation"
    assert planted and not untouched
    assert "precision" in {c.check for c in inv.checks if not c.passed}
    assert inv.answer.cause_type == "pipeline_data_bug"


@pytest.mark.parametrize(
    ("name", "metric"),
    [
        ("dropped_filter", "late_share"),
        ("double_count_join", "sales"),
        ("wrong_date_column", "sales"),
    ],
)
def test_dashboard_bugs(name, metric, toy_config, toy_db, tmp_path):
    params = {"target": 0, "switch": WEEK25.isoformat()}
    applied, planted, _, inv = plant(name, metric, params, toy_config, toy_db, tmp_path)
    assert applied.labels.cause_type == "dashboard_logic_bug"
    assert applied.labels.where_object == f"{metric}_weekly" and applied.labels.owner == ["shop-bi"]
    assert applied.extra_changes[0]["kind"] == "dashboard_edit"
    # a config bug changes no data, so 'untouched' data would still read wrong through the
    # patched query; the unpatched dashboard agreeing exactly is tested in test_reconcile
    assert planted  # the dashboard reads at least 10% off the official number
    assert inv.reconcile.mismatch
    assert (inv.answer.cause_type, inv.answer.object) == ("dashboard_logic_bug", f"{metric}_weekly")


@pytest.mark.parametrize(
    ("name", "metric"),
    [
        ("freight_excluded", "takings"),
        ("counting_rule_changed", "sales"),
        ("currency_changed", "takings"),
    ],
)
def test_definition_changes(name, metric, toy_config, toy_db, tmp_path):
    params = {"target": 0, "switch": WEEK25.isoformat()}
    applied, planted, _, inv = plant(name, metric, params, toy_config, toy_db, tmp_path)
    assert (applied.labels.cause_type, applied.labels.where_object) == ("definition_change", metric)
    assert applied.labels.owner == ["sales-analytics"]
    assert (
        applied.config_patch["metrics"][metric]["versions"][0]["valid_from"] == WEEK25.isoformat()
    )
    assert planted
    # the dashboard was updated with the definition, so it agrees with it: no dashboard bug
    assert not inv.reconcile.mismatch
    assert (inv.answer.cause_type, inv.answer.object) == ("definition_change", metric)
