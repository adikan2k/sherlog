import json
import shutil
from datetime import date

import duckdb
import pytest
import yaml

from evals.simulate import background_changelog, build_context, pipeline_log
from tests.toy import TOY_DIR

OWNERS = yaml.safe_load((TOY_DIR / "context" / "owners.yaml").read_text())
WED = date(2024, 6, 26)


def read_jsonl(path):
    return [json.loads(line) for line in path.read_text().splitlines() if line]


def test_background_is_seeded(toy_config):
    a = background_changelog(toy_config, OWNERS, seed=7)
    assert a == background_changelog(toy_config, OWNERS, seed=7)
    assert a != background_changelog(toy_config, OWNERS, seed=8)
    assert len(a) == 80


def test_background_entries_are_marked_and_in_range(toy_config):
    allowed = {"metric:" + m for m in toy_config.metrics} | {"table:sales", "pipeline:load_sales"}
    for entry in background_changelog(toy_config, OWNERS, seed=7):
        assert entry["simulated"] is True
        assert toy_config.data_start <= date.fromisoformat(entry["date"])
        assert entry["object"] in allowed or entry["object"].startswith("dashboard:")
        assert entry["team"] in OWNERS["teams"]


def test_background_is_sorted_with_ids_in_order(toy_config):
    entries = background_changelog(toy_config, OWNERS, seed=7)
    assert [e["date"] for e in entries] == sorted(e["date"] for e in entries)
    assert [e["id"] for e in entries] == [f"CHG-{i:04d}" for i in range(1, 81)]


def test_pipeline_log_matches_the_database(toy_db, toy_config):
    with duckdb.connect(str(toy_db), read_only=True) as con:
        rows = pipeline_log(con, toy_config, seed=1)
    day = next(r for r in rows if r["run_date"] == "2024-01-01")
    assert day == day | {"pipeline": "load_sales", "table": "sales", "status": "success"}
    assert day["rows_loaded"] == 21  # day 0 carries the extra row
    assert day["simulated"] is True
    assert {r["rows_loaded"] for r in rows} == {20, 21}


def test_pipeline_log_covers_every_day(toy_db, toy_config):
    with duckdb.connect(str(toy_db), read_only=True) as con:
        rows = pipeline_log(con, toy_config, seed=1)
    days = (toy_config.data_end - toy_config.data_start).days + 7
    assert len(rows) == days


def test_pipeline_log_has_a_row_for_an_empty_day(toy_db, toy_config, tmp_path):
    copy = tmp_path / "copy.duckdb"
    shutil.copy(toy_db, copy)
    with duckdb.connect(str(copy)) as con:
        con.execute("DELETE FROM sales WHERE CAST(sold_at AS DATE) = ?", [WED])
        rows = pipeline_log(con, toy_config, seed=1)
    day = next(r for r in rows if r["run_date"] == WED.isoformat())
    assert day["rows_loaded"] == 0 and day["status"] == "success"


def test_pipeline_log_timings_are_seeded(toy_db, toy_config):
    with duckdb.connect(str(toy_db), read_only=True) as con:
        assert pipeline_log(con, toy_config, seed=1) == pipeline_log(con, toy_config, seed=1)
        first = pipeline_log(con, toy_config, seed=1)[0]
    assert first["started_at"] < first["finished_at"]


def test_build_context_writes_three_files(toy_db, toy_config, tmp_path):
    extra = {
        "id": "CHG-C001",
        "date": "2024-06-25",
        "kind": "pipeline_deploy",
        "object": "pipeline:load_sales",
        "summary": "planted",
        "team": "shop-data",
        "simulated": True,
    }
    with duckdb.connect(str(toy_db), read_only=True) as con:
        build_context(con, toy_config, TOY_DIR / "context", tmp_path, seed=1, extra_changes=[extra])
    assert yaml.safe_load((tmp_path / "owners.yaml").read_text()) == OWNERS
    # the toy has no background log; the planted entry is renumbered like any other
    assert read_jsonl(tmp_path / "changelog.jsonl") == [extra | {"id": "CHG-0001"}]
    assert len(read_jsonl(tmp_path / "pipeline_runs.jsonl")) > 100


def test_build_context_writes_the_document_index(toy_db, toy_config, tmp_path):
    # a case world's own config (here with a sales v2) decides which definitions it indexes
    from datetime import date

    from agent.config import MetricVersion
    from agent.retrieve import search

    sales = toy_config.metrics["sales"]
    v2 = MetricVersion(version=2, valid_from=date(2024, 6, 24), numerator="SUM(amount) * 2")
    world = toy_config.model_copy(
        update={
            "metrics": {**toy_config.metrics, "sales": sales.model_copy(update={"versions": [v2]})}
        }
    )
    with duckdb.connect(str(toy_db), read_only=True) as con:
        build_context(con, toy_config, TOY_DIR / "context", tmp_path, seed=1, index_config=world)
    hits = search(tmp_path / "docs.sqlite", "sales definition", as_of=date(2024, 6, 24))
    ids = [h.doc_id for h in hits]
    # v2 is current and first; v1 ended the day before, so it is stale and comes after
    # every current document (the toy's other metric also mentions sales)
    assert ids[0] == "definition-sales-v2" and ids[-1] == "definition-sales-v1"
    assert hits[-1].stale and not hits[0].stale


def test_pipeline_edit_is_applied(toy_db, toy_config, tmp_path):
    edit = {"pipeline": "load_sales", "run_date": WED.isoformat(), "set": {"status": "failed"}}
    with duckdb.connect(str(toy_db), read_only=True) as con:
        build_context(con, toy_config, TOY_DIR / "context", tmp_path, seed=1, pipeline_edits=[edit])
    runs = read_jsonl(tmp_path / "pipeline_runs.jsonl")
    assert next(r for r in runs if r["run_date"] == WED.isoformat())["status"] == "failed"
    assert sum(r["status"] == "failed" for r in runs) == 1


def test_pipeline_edit_for_a_missing_day_is_an_error(toy_db, toy_config, tmp_path):
    edit = {"pipeline": "load_sales", "run_date": "2030-01-01", "set": {"status": "failed"}}
    with duckdb.connect(str(toy_db), read_only=True) as con, pytest.raises(ValueError):
        build_context(con, toy_config, TOY_DIR / "context", tmp_path, seed=1, pipeline_edits=[edit])


# --- final review, finding 2: planted entries must not stand out ------------------------


def test_planted_entries_share_the_id_space(toy_db, toy_config, tmp_path):
    src = tmp_path / "src"
    src.mkdir()
    (src / "owners.yaml").write_text((TOY_DIR / "context" / "owners.yaml").read_text())
    background = background_changelog(toy_config, OWNERS, seed=3, n=5)
    (src / "changelog.jsonl").write_text("\n".join(json.dumps(e) for e in background) + "\n")
    planted = {
        "id": "planted",
        "date": "2024-03-04",
        "kind": "pipeline_deploy",
        "object": "pipeline:load_sales",
        "summary": "planted",
        "team": "shop-data",
        "simulated": True,
    }
    with duckdb.connect(str(toy_db), read_only=True) as con:
        build_context(con, toy_config, src, tmp_path / "out", seed=1, extra_changes=[planted])
    entries = read_jsonl(tmp_path / "out" / "changelog.jsonl")
    assert [e["id"] for e in entries] == [f"CHG-{i:04d}" for i in range(1, 7)]
    assert [e["date"] for e in entries] == sorted(e["date"] for e in entries)
