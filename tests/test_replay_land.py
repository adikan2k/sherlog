"""Landing a day and the real load log (D-082, spec 5.3)."""

import json
import os
from datetime import date

import duckdb
import pytest

from agent.context import RunContext
from agent.validate import _check_pipeline_log
from replay import land
from replay.land import backfill, land_day, log_load
from tests.replay_world import landing_config, write_archive

DAY = date(2024, 2, 7)


@pytest.fixture
def world(toy_daily_config, tmp_path):
    archive = write_archive(tmp_path / "archive")
    rc = landing_config(toy_daily_config).replay
    return archive, tmp_path / "landing", rc


def rows_in(folder):
    with duckdb.connect() as con:
        return con.execute(
            f"SELECT COUNT(*), COUNT(DISTINCT sale_id) FROM read_parquet('{folder.as_posix()}/*.parquet')"
        ).fetchone()


def test_landing_a_day_twice_does_not_double_it(world):
    archive, landing, rc = world
    first = land_day(archive, landing, rc, DAY)
    second = land_day(archive, landing, rc, DAY)
    assert first == second > 0
    assert [p.name for p in (landing / "sales").iterdir()] == ["2024-02-07.parquet"]
    assert rows_in(landing / "sales") == (first, first)


def test_a_doubled_day_has_two_files_with_the_same_rows(world):
    archive, landing, rc = world
    rows = land_day(archive, landing, rc, DAY, double=True)
    names = sorted(p.name for p in (landing / "sales").iterdir())
    assert names == ["2024-02-07-again.parquet", "2024-02-07.parquet"]
    assert rows_in(landing / "sales") == (2 * rows, rows)


def test_a_reader_never_sees_a_half_file(world, monkeypatch):
    archive, landing, rc = world
    seen = []
    real = os.replace

    def watch(src, dst):
        seen.append((os.path.basename(src), os.path.exists(dst), rows_in_file(src)))
        real(src, dst)

    def rows_in_file(path):
        with duckdb.connect() as con:
            return con.execute(
                f"SELECT COUNT(*) FROM read_parquet('{str(path).replace(os.sep, '/')}')"
            ).fetchone()[0]

    monkeypatch.setattr(land.os, "replace", watch)
    rows = land_day(archive, landing, rc, DAY)
    assert len(seen) == 1
    name, target_existed, rows_written = seen[0]
    assert not name.endswith(".parquet")  # written under another name, so the glob skips it
    assert not target_existed
    assert rows_written == rows


def test_the_load_log_uses_the_simulated_clock(tmp_path):
    log_load(tmp_path, "load_sales", "sales", DAY, 40, "success", simulated=False)
    (line,) = (tmp_path / "pipeline_runs.jsonl").read_text(encoding="utf-8").splitlines()
    assert json.loads(line) == {
        "pipeline": "load_sales",
        "table": "sales",
        "run_date": "2024-02-07",
        "status": "success",
        "rows_loaded": 40,
        "started_at": "2024-02-07T06:00:00",
        "finished_at": "2024-02-07T06:05:00",
        "simulated": False,
    }


def test_validate_reads_the_replay_load_log(toy_daily_ctx, tmp_path):
    log_load(tmp_path, "load_sales", "sales", DAY, 40, "success", simulated=False)
    log_load(tmp_path, "load_sales", "sales", date(2024, 2, 8), 0, "failed", simulated=True)
    ctx = RunContext(con=toy_daily_ctx.con, config=toy_daily_ctx.config, context_dir=tmp_path)
    pipeline = ctx.config.pipelines["load_sales"]
    assert _check_pipeline_log(ctx, "load_sales", pipeline, DAY).passed
    failed = _check_pipeline_log(ctx, "load_sales", pipeline, date(2024, 2, 8))
    assert not failed.passed
    assert "failed" in failed.detail


def test_backfill_lands_and_logs_every_day(world, tmp_path):
    archive, landing, rc = world
    context = tmp_path / "context"
    context.mkdir()
    total = backfill(
        archive, landing, context, rc, "load_sales", date(2024, 1, 30), date(2024, 2, 2)
    )
    assert sorted(p.name for p in (landing / "sales").iterdir()) == [
        "2024-01-30.parquet",
        "2024-01-31.parquet",
        "2024-02-01.parquet",
        "2024-02-02.parquet",
    ]
    assert rows_in(landing / "sales")[0] == total
    runs = [
        json.loads(x)
        for x in (context / "pipeline_runs.jsonl").read_text(encoding="utf-8").splitlines()
    ]
    assert [r["run_date"] for r in runs] == ["2024-01-30", "2024-01-31", "2024-02-01", "2024-02-02"]
    assert {r["status"] for r in runs} == {"success"} and not any(r["simulated"] for r in runs)
    assert sum(r["rows_loaded"] for r in runs) == total
