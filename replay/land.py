"""Landing a day and the real load log (D-082, spec 5.3).

The archive holds one Parquet file per month (`YYYY-MM.parquet`). Landing a day copies that
day's rows into `<landing>/<table>/<day>.parquet`, written under a temporary name and then
renamed, so a reader never sees half a file; landing the same day again replaces its file.
A planted double (`double=True`) also writes `<day>-again.parquet` with the same rows.

The load log is the real one for a replay: one line per load, with the fields the simulated
log uses. Its times come from the simulated clock (the day itself), never the computer's.
"""

from __future__ import annotations

import json
import os
from datetime import date, timedelta
from pathlib import Path

import duckdb

from agent.config import ReplayConfig

START = "06:00:00"
FINISH = "06:05:00"


def _write(con: duckdb.DuckDBPyConnection, select: str, out: Path) -> int:
    """Write a query's rows to `out` through a temporary name the landing glob skips, and
    return how many rows were written."""
    tmp = out.with_name(out.name + ".tmp")
    rows = con.execute(f"COPY ({select}) TO '{tmp.as_posix()}' (FORMAT parquet)").fetchone()[0]
    os.replace(tmp, out)
    return rows


def _land(
    con: duckdb.DuckDBPyConnection,
    source: str,
    landing_dir: Path,
    rc: ReplayConfig,
    day: date,
    double: bool = False,
) -> int:
    folder = landing_dir / rc.table
    folder.mkdir(parents=True, exist_ok=True)
    on_day = f"DATE '{day.isoformat()}'"
    select = f'SELECT * FROM {source} WHERE CAST("{rc.day_column}" AS DATE) = {on_day}'
    rows = _write(con, select, folder / f"{day.isoformat()}.parquet")
    if double:
        _write(con, select, folder / f"{day.isoformat()}-again.parquet")
    return rows


def _month(archive_dir: Path, day: date) -> str:
    return (archive_dir / f"{day:%Y-%m}.parquet").as_posix()


def land_day(
    archive_dir: Path, landing_dir: Path, rc: ReplayConfig, day: date, double: bool = False
) -> int:
    """Land one day's rows from the archive and return how many there are (counted once)."""
    with duckdb.connect() as con:
        source = f"read_parquet('{_month(archive_dir, day)}')"
        return _land(con, source, landing_dir, rc, day, double)


def log_load(
    context_dir: Path, pipeline: str, table: str, day: date, rows: int, status: str, simulated: bool
) -> None:
    """Append one load to the run's `pipeline_runs.jsonl`, timed by the simulated clock."""
    line = {
        "pipeline": pipeline,
        "table": table,
        "run_date": day.isoformat(),
        "status": status,
        "rows_loaded": rows,
        "started_at": f"{day.isoformat()}T{START}",
        "finished_at": f"{day.isoformat()}T{FINISH}",
        "simulated": simulated,
    }
    with open(context_dir / "pipeline_runs.jsonl", "a", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(line) + "\n")


def backfill(
    archive_dir: Path,
    landing_dir: Path,
    context_dir: Path,
    rc: ReplayConfig,
    pipeline: str,
    first: date,
    last: date,
) -> int:
    """Land and log every day from `first` to `last` (the history before the replay starts)."""
    total, day, month = 0, first, None
    with duckdb.connect() as con:  # one connection, each month read once
        while day <= last:
            if month != f"{day:%Y-%m}":
                month = f"{day:%Y-%m}"
                con.execute(
                    "CREATE OR REPLACE TEMP TABLE month AS "
                    f"SELECT * FROM read_parquet('{_month(archive_dir, day)}')"
                )
            rows = _land(con, "month", landing_dir, rc, day)
            log_load(context_dir, pipeline, rc.table, day, rows, "success", simulated=False)
            total += rows
            day += timedelta(days=1)
    return total
