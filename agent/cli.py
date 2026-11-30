"""Command line for the pipeline itself.

    python -m agent.cli load --dataset NAME     build the database from the raw files

Exit code 0 means it worked. Exit code 2 means the request could not be carried
out, and one line on stderr says why.
"""

import argparse
import sys
from pathlib import Path

from agent import paths
from agent.config import load_config
from agent.load import LoadError, load_dataset


def _load(args: argparse.Namespace) -> int:
    config = load_config(args.config or paths.dataset_dir(args.dataset))
    raw_dir = args.raw or paths.repo_root() / "data" / "raw" / args.dataset
    db_path = args.db or paths.base_db(args.dataset)
    try:
        report = load_dataset(config, raw_dir, db_path)
    except LoadError as error:
        print(f"load failed: {error}", file=sys.stderr)
        return 2
    for table, count in report.rows.items():
        print(f"{table:<20} {count:>10,} rows")
    print(f"fingerprint {report.fingerprint}")
    print(f"database    {db_path}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m agent.cli")
    commands = parser.add_subparsers(dest="command", required=True)

    load = commands.add_parser("load", help="build the database from the raw files")
    load.add_argument("--dataset", required=True)
    load.add_argument("--config", type=Path, help="dataset folder (default: semantic/<dataset>)")
    load.add_argument("--raw", type=Path, help="raw files folder (default: data/raw/<dataset>)")
    load.add_argument("--db", type=Path, help="database file (default: the data folder)")
    load.set_defaults(run=_load)

    args = parser.parse_args(argv)
    return args.run(args)


if __name__ == "__main__":
    sys.exit(main())
