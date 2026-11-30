"""Command line for the pipeline itself.

    python -m agent.cli load --dataset NAME                        build the database
    python -m agent.cli run  --dataset NAME --metric M --week D    investigate one alert

Exit code 0 means it worked. Exit code 2 means the request could not be carried
out, and one line on stderr says why.
"""

import argparse
import sys
from datetime import date
from pathlib import Path

from pydantic import ValidationError

from agent import paths
from agent.config import load_config
from agent.context import open_context
from agent.load import LoadError, load_dataset
from agent.record import Alert
from agent.report import render_report, save_run
from agent.runner import run_b1


def _fail(message: str) -> int:
    print(message, file=sys.stderr)
    return 2


def _load(args: argparse.Namespace) -> int:
    config = load_config(args.config or paths.dataset_dir(args.dataset))
    raw_dir = args.raw or paths.repo_root() / "data" / "raw" / args.dataset
    db_path = args.db or paths.base_db(args.dataset)
    try:
        report = load_dataset(config, raw_dir, db_path)
    except LoadError as error:
        return _fail(f"load failed: {error}")
    for table, count in report.rows.items():
        print(f"{table:<20} {count:>10,} rows")
    print(f"fingerprint {report.fingerprint}")
    print(f"database    {db_path}")
    return 0


def _run(args: argparse.Namespace) -> int:
    config = load_config(args.config or paths.dataset_dir(args.dataset))
    if args.metric not in config.metrics:
        return _fail(f"unknown metric {args.metric}; choose one of: {', '.join(config.metrics)}")
    try:
        week = date.fromisoformat(args.week)
    except ValueError:
        return _fail(f"--week {args.week} is not a date; use YYYY-MM-DD, a Monday")
    try:
        alert = Alert(metric=args.metric, week_start=week)
    except ValidationError as error:
        return _fail(error.errors()[0]["msg"].removeprefix("Value error, "))
    if not config.data_start <= week <= config.data_end:
        return _fail(
            f"week {week} is outside the data: weeks from {config.data_start} "
            f"to {config.data_end} can be investigated"
        )
    db_path = args.db or paths.base_db(args.dataset)
    if not db_path.is_file():
        return _fail(f"no database at {db_path}; build it with: python -m agent.cli load")
    context_dir = args.context or paths.data_dir() / args.dataset / "base" / "context"
    if not context_dir.is_dir():
        return _fail(
            f"no company context at {context_dir}; build it with: python -m evals.cli context"
        )

    with open_context(db_path, config, context_dir) as ctx:
        inv = run_b1(alert, ctx)
    out = args.out or paths.data_dir() / "runs" / args.dataset / f"{args.metric}_{week}.json"
    save_run(inv, out)
    print(render_report(inv))
    print(f"saved {out}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m agent.cli")
    commands = parser.add_subparsers(dest="command", required=True)

    load = commands.add_parser("load", help="build the database from the raw files")
    load.add_argument("--dataset", required=True)
    load.add_argument("--config", type=Path, help="dataset folder (default: semantic/<dataset>)")
    load.add_argument("--raw", type=Path, help="raw files folder (default: data/raw/<dataset>)")
    load.add_argument("--db", type=Path, help="database file (default: the data folder)")
    load.set_defaults(handler=_load)

    run = commands.add_parser("run", help="investigate one alert with statistics only (B1)")
    run.add_argument("--dataset", required=True)
    run.add_argument("--metric", required=True)
    run.add_argument("--week", required=True, help="the Monday of the alert week, YYYY-MM-DD")
    run.add_argument("--config", type=Path, help="dataset folder (default: semantic/<dataset>)")
    run.add_argument("--db", type=Path, help="database file (default: the base database)")
    run.add_argument("--context", type=Path, help="company context folder (default: the base one)")
    run.add_argument("--out", type=Path, help="where to save the run (default: the data folder)")
    run.set_defaults(handler=_run)

    args = parser.parse_args(argv)
    return args.handler(args)


if __name__ == "__main__":
    sys.exit(main())
