"""Command line for the evaluation side: simulated context, planted cases, scoring.

python -m evals.cli changelog --dataset NAME --seed N   regenerate the committed background log
python -m evals.cli context   --dataset NAME            build the context for the untouched data
"""

import argparse
import sys

import duckdb
import yaml

from agent import paths
from agent.config import load_config
from evals.simulate import background_changelog, build_context, write_jsonl

DEFAULT_CONTEXT_SEED = 20261130


def _changelog(args: argparse.Namespace) -> int:
    config = load_config(paths.dataset_dir(args.dataset))
    src = paths.context_src_dir(args.dataset)
    owners = yaml.safe_load((src / "owners.yaml").read_text(encoding="utf-8"))
    entries = background_changelog(config, owners, seed=args.seed)
    write_jsonl(src / "changelog.jsonl", entries)
    print(f"wrote {len(entries)} background entries to {src / 'changelog.jsonl'}")
    return 0


def _context(args: argparse.Namespace) -> int:
    config = load_config(paths.dataset_dir(args.dataset))
    db_path = paths.base_db(args.dataset)
    if not db_path.is_file():
        print(f"no database at {db_path}; run: python -m agent.cli load", file=sys.stderr)
        return 2
    out = paths.data_dir() / args.dataset / "base" / "context"
    with duckdb.connect(str(db_path), read_only=True) as con:
        build_context(con, config, paths.context_src_dir(args.dataset), out, seed=args.seed)
    print(f"context written to {out}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m evals.cli")
    commands = parser.add_subparsers(dest="command", required=True)

    changelog = commands.add_parser("changelog", help="regenerate the background change log")
    changelog.add_argument("--dataset", required=True)
    changelog.add_argument("--seed", type=int, required=True)
    changelog.set_defaults(run=_changelog)

    context = commands.add_parser("context", help="build the context for the untouched data")
    context.add_argument("--dataset", required=True)
    context.add_argument("--seed", type=int, default=DEFAULT_CONTEXT_SEED)
    context.set_defaults(run=_context)

    args = parser.parse_args(argv)
    return args.run(args)


if __name__ == "__main__":
    sys.exit(main())
