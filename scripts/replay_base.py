"""The calibration database for a replayed dataset (D-082, plan task 9): its archive up to
a day, landed one file per month and loaded as the dataset's base database, so the
backtests (`python -m evals.cli backtest --dataset <name> ...`) read only data from before
the replay window.

    uv run python -m scripts.replay_base --dataset airline --until 2022-11-30

Then build its context (`python -m evals.cli context --dataset airline`) and run the
backtests. The base's landing folder sits beside the base database in the data folder.
"""

from __future__ import annotations

import argparse
import os
import shutil
from datetime import date
from pathlib import Path

import duckdb

from agent import paths
from agent.config import DatasetConfig, load_config
from agent.load import load_dataset


def build_base(
    config: DatasetConfig, archive_dir: Path, landing_dir: Path, db_path: Path, until: date
) -> int:
    """Land every archive row on or before `until` (one file per month) and build the
    database over it. Returns the rows landed."""
    rc = config.replay
    folder = landing_dir / rc.table
    shutil.rmtree(folder, ignore_errors=True)
    folder.mkdir(parents=True)
    total = 0
    with duckdb.connect() as con:
        for month in sorted(archive_dir.glob("*.parquet")):
            if month.stem > f"{until:%Y-%m}":
                continue
            out = folder / month.name
            tmp = out.with_name(out.name + ".tmp")
            on_or_before = f"DATE '{until.isoformat()}'"
            select = (
                f"SELECT * FROM read_parquet('{month.as_posix()}') "
                f'WHERE CAST("{rc.day_column}" AS DATE) <= {on_or_before}'
            )
            total += con.execute(
                f"COPY ({select}) TO '{tmp.as_posix()}' (FORMAT parquet)"
            ).fetchone()[0]
            os.replace(tmp, out)
    db_path.unlink(missing_ok=True)
    load_dataset(config, landing_dir, db_path)
    return total


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m scripts.replay_base")
    parser.add_argument("--dataset", required=True)
    parser.add_argument("--until", type=date.fromisoformat, required=True)
    args = parser.parse_args()
    config = load_config(paths.dataset_dir(args.dataset))
    db = paths.base_db(args.dataset)
    db.parent.mkdir(parents=True, exist_ok=True)
    rows = build_base(
        config,
        paths.data_dir() / "archive" / args.dataset,
        db.parent / "base" / "landing",
        db,
        args.until,
    )
    print(f"{args.dataset}: {rows:,} rows up to {args.until} in {db}")


if __name__ == "__main__":
    main()
