"""A built case carries its own copy of the config, patched by its template (D-028)."""

import shutil
from datetime import date, timedelta

import yaml

from agent.config import load_config
from agent.context import open_context
from agent.metrics import weekly_series
from evals.build import materialise, recipe_hash, setup_digest
from evals.recipes import Labels, load_eval_config
from evals.templates.base import Applied, Template
from tests.test_recipes import a_case
from tests.toy import TOY_DIR, WEEK25

EVAL = load_eval_config(TOY_DIR / "eval.yaml")
HALF = {"version": 2, "valid_from": "2024-06-26", "numerator": "SUM(amount) / 2"}
DASH = "-- SIMULATED dashboard query for sales\nSELECT 1 AS week_start, 2 AS value"


def patching(patch: dict) -> Template:
    def apply(con, alert, params, env):
        return Applied(
            labels=Labels(cause_type="no_real_change", owner=[], why="none"), config_patch=patch
        )

    return Template("patcher", None, lambda env: None, apply, lambda *a: True)


def build(toy_config, toy_db, tmp_path, patch, dashboards_src=None):
    case = a_case(template="patcher")
    return materialise(
        case,
        toy_config,
        EVAL,
        toy_db,
        TOY_DIR / "context",
        tmp_path / "built",
        {"patcher": patching(patch)},
        config_src=TOY_DIR,
        dashboards_src=dashboards_src or tmp_path / "no-dashboards",
    )[0]


def test_built_case_has_its_own_config_copy(toy_config, toy_db, tmp_path):
    built = build(toy_config, toy_db, tmp_path, {})
    assert (built.config_dir / "dataset.yaml").is_file()
    assert (built.config_dir / "metrics.yaml").is_file()
    assert built.dashboards_dir.is_dir()


def test_config_patch_adds_a_version_only_in_the_case(toy_config, toy_db, tmp_path):
    before = (TOY_DIR / "metrics.yaml").read_text()
    built = build(toy_config, toy_db, tmp_path, {"metrics": {"takings": {"versions": [HALF]}}})
    case_metrics = yaml.safe_load((built.config_dir / "metrics.yaml").read_text())
    assert case_metrics["metrics"]["takings"]["versions"][0]["version"] == 2
    assert (TOY_DIR / "metrics.yaml").read_text() == before


def test_dashboard_patch_replaces_one_file(toy_config, toy_db, tmp_path):
    src = tmp_path / "dash_src"
    src.mkdir()
    (src / "sales.sql").write_text("-- original")
    (src / "takings.sql").write_text("-- untouched")
    built = build(toy_config, toy_db, tmp_path, {"dashboards": {"sales": DASH}}, src)
    assert (built.dashboards_dir / "sales.sql").read_text() == DASH
    assert (built.dashboards_dir / "takings.sql").read_text() == "-- untouched"


def test_changing_a_dashboard_file_rebuilds_the_case(toy_config, toy_db, tmp_path):
    src = tmp_path / "dash_src"
    src.mkdir()
    (src / "sales.sql").write_text("-- one")
    first = setup_digest(toy_config, EVAL, TOY_DIR / "context", "segment_drop", dashboards_src=src)
    (src / "sales.sql").write_text("-- two")
    second = setup_digest(toy_config, EVAL, TOY_DIR / "context", "segment_drop", dashboards_src=src)
    case = a_case()
    assert recipe_hash(case, "fp", first) != recipe_hash(case, "fp", second)


def test_runs_load_config_from_the_case_folder(toy_config, toy_db, tmp_path):
    built = build(toy_config, toy_db, tmp_path, {"metrics": {"takings": {"versions": [HALF]}}})
    config = load_config(built.config_dir)
    week26 = WEEK25 + timedelta(weeks=1)
    with open_context(built.db_path, config, built.context_dir, built.dashboards_dir) as ctx:
        series, _ = weekly_series(ctx.con, ctx.config.metrics["takings"], week26, week26)
        assert ctx.dashboards_dir == built.dashboards_dir
    assert series[week26].value == 710  # halved by the patched version, only in this case
    assert date(2024, 6, 26) == date.fromisoformat(HALF["valid_from"])


def test_missing_dashboards_folder_gives_an_empty_one(toy_config, toy_db, tmp_path):
    built = build(toy_config, toy_db, tmp_path, {})
    assert list(built.dashboards_dir.iterdir()) == []
    shutil.rmtree(built.dashboards_dir.parent)
