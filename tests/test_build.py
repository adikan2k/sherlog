import shutil

import duckdb
import pytest

from agent.context import open_context
from agent.runner import run_b1
from evals.build import BuildError, build_case, recipe_hash
from evals.recipes import Labels, load_eval_config
from tests.test_recipes import a_case
from tests.toy import TOY_DIR, WEEK25

EVAL = load_eval_config(TOY_DIR / "eval.yaml")


def build(case, toy_config, toy_db, out_root):
    return build_case(
        case, toy_config, EVAL, toy_db, TOY_DIR / "context", out_root, config_src=TOY_DIR
    )


def week25_north(db_path):
    with duckdb.connect(str(db_path), read_only=True) as con:
        return con.execute(
            "SELECT list(sale_id ORDER BY sale_id) FROM sales WHERE region = 'north' "
            "AND sold_at >= DATE '2024-06-24' AND sold_at < DATE '2024-07-01'"
        ).fetchone()[0]


def test_recipe_hash_changes_with_params_and_with_base():
    base = recipe_hash(a_case(), "fp1")
    assert base == recipe_hash(a_case(), "fp1")
    assert base != recipe_hash(
        a_case(params={"dimension": "region", "segment": "north", "fraction": 0.6}), "fp1"
    )
    assert base != recipe_hash(a_case(), "fp2")
    assert base == recipe_hash(a_case(id="other-id"), "fp1")  # the id is a name, not the recipe


def test_build_writes_database_context_and_done(toy_config, toy_db, tmp_path):
    built = build(a_case(), toy_config, toy_db, tmp_path)
    assert built.db_path.is_file()
    assert {p.name for p in built.context_dir.iterdir()} == {
        "owners.yaml",
        "changelog.jsonl",
        "pipeline_runs.jsonl",
        "docs.sqlite",  # the world's document index (D-056)
    }
    assert (built.db_path.parent / "DONE").is_file()


def test_build_is_cached(toy_config, toy_db, tmp_path):
    first = build(a_case(), toy_config, toy_db, tmp_path)
    stamp = first.db_path.stat().st_mtime_ns
    second = build(a_case(), toy_config, toy_db, tmp_path)
    assert second == first and second.db_path.stat().st_mtime_ns == stamp


def test_unfinished_build_is_redone(toy_config, toy_db, tmp_path):
    first = build(a_case(), toy_config, toy_db, tmp_path)
    (first.db_path.parent / "DONE").unlink()
    first.db_path.write_bytes(b"half-written")
    again = build(a_case(), toy_config, toy_db, tmp_path)
    assert len(week25_north(again.db_path)) == 36


def test_build_twice_gives_identical_data(toy_config, toy_db, tmp_path):
    a = build(a_case(), toy_config, toy_db, tmp_path / "a")
    b = build(a_case(), toy_config, toy_db, tmp_path / "b")
    assert week25_north(a.db_path) == week25_north(b.db_path)


def test_different_seed_removes_different_rows(toy_config, toy_db, tmp_path):
    a = build(a_case(), toy_config, toy_db, tmp_path / "a")
    b = build(a_case(seed="test:2"), toy_config, toy_db, tmp_path / "b")
    assert week25_north(a.db_path) != week25_north(b.db_path)


def test_build_fails_if_labels_do_not_match(toy_config, toy_db, tmp_path):
    wrong = a_case(labels=Labels(cause_type="no_real_change", owner=[], why="none"))
    with pytest.raises(BuildError, match="labels"):
        build(wrong, toy_config, toy_db, tmp_path)


def test_built_case_runs_through_b1(toy_config, toy_db, tmp_path):
    built = build(a_case(), toy_config, toy_db, tmp_path)
    with open_context(built.db_path, toy_config, built.context_dir) as ctx:
        inv = run_b1(a_case().alert, ctx)
    first = inv.attribution.ranked[0]
    assert (first.dimension, first.segment) == ("region", "north")
    assert inv.classification.cause_type == "internal_business_change"
    assert inv.alert.week_start == WEEK25


# --- final review, finding 1: the cache key covers the whole setup ----------------------


def test_changing_the_setup_rebuilds_the_case(toy_config, toy_db, tmp_path):
    first = build(a_case(), toy_config, toy_db, tmp_path)
    src = tmp_path / "ctx_src"
    shutil.copytree(TOY_DIR / "context", src)
    (src / "owners.yaml").write_text(
        (src / "owners.yaml").read_text().replace("shop-data", "data-team"), encoding="utf-8"
    )
    again = build_case(a_case(), toy_config, EVAL, toy_db, src, tmp_path, config_src=TOY_DIR)
    assert again.db_path.parent != first.db_path.parent


def test_a_cache_hit_still_checks_the_labels(toy_config, toy_db, tmp_path):
    build(a_case(), toy_config, toy_db, tmp_path)
    wrong = a_case(labels=Labels(cause_type="no_real_change", owner=[], why="none"))
    with pytest.raises(BuildError, match="labels"):
        build(wrong, toy_config, toy_db, tmp_path)
