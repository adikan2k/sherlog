"""Command line for the pipeline itself.

    python -m agent.cli load --dataset NAME                        build the database
    python -m agent.cli run  --dataset NAME --metric M --week D    investigate one alert (B1+)
    python -m agent.cli investigate --dataset NAME --metric M --week D [--auto-approve]
                                                                   the agent, with approval

Exit code 0 means it worked. Exit code 2 means the request could not be carried
out, and one line on stderr says why.
"""

import argparse
import os
import sys
from datetime import date
from pathlib import Path

from agent import paths
from agent.config import load_config
from agent.context import open_context
from agent.env import load_env
from agent.graph import investigate
from agent.llm import Budget, ModelUnavailable, OpenAIClient, load_prices
from agent.load import LoadError, load_dataset
from agent.period import Period, check_start
from agent.record import Alert
from agent.report import render_report, save_run
from agent.runner import run_b1
from agent.trace import Tracer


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


def check_request(
    dataset: str,
    metric: str,
    week: str,
    config_dir: Path | None = None,
    db: Path | None = None,
    context: Path | None = None,
):
    """(config, alert, database, context folder), or the message saying what is wrong.
    Shared with the MCP server, so a caller there meets the same rules (D-077)."""
    config = load_config(config_dir or paths.dataset_dir(dataset))
    if metric not in config.metrics:
        return f"unknown metric {metric}; choose one of: {', '.join(config.metrics)}"
    try:
        day = date.fromisoformat(week)
    except ValueError:
        monday = ", a Monday" if config.grain == "week" else ""
        return f"--week {week} is not a date; use YYYY-MM-DD{monday}"
    if problem := check_start(config.grain, day):
        return problem
    alert = Alert(metric=metric, week_start=day)
    if not config.data_start <= day <= config.data_end:
        return (
            f"{config.grain} {day} is outside the data: {config.grain}s from {config.data_start} "
            f"to {config.data_end} can be investigated"
        )
    db_path = db or paths.base_db(dataset)
    if not db_path.is_file():
        return f"no database at {db_path}; build it with: python -m agent.cli load"
    context_dir = context or paths.data_dir() / dataset / "base" / "context"
    if not context_dir.is_dir():
        return f"no company context at {context_dir}; build it with: python -m evals.cli context"
    return config, alert, db_path, context_dir


def _request(args: argparse.Namespace):
    return check_request(args.dataset, args.metric, args.week, args.config, args.db, args.context)


def _run(args: argparse.Namespace) -> int:
    request = _request(args)
    if isinstance(request, str):
        return _fail(request)
    config, alert, db_path, context_dir = request
    week = alert.week_start

    with open_context(db_path, config, context_dir) as ctx:
        inv = run_b1(alert, ctx)
    out = args.out or paths.data_dir() / "runs" / args.dataset / f"{args.metric}_{week}.json"
    save_run(inv, out)
    print(render_report(inv, Period(config.grain)))
    print(f"saved {out}")
    return 0


DEFAULT_MODEL = "gpt-6-luna"


def ask(payload: dict, read=input, write=print) -> dict:
    """Show the draft and read approve, edit or reject from the terminal."""
    if payload.get("error"):
        write(f"refused: {payload['error']}")
    write(payload["report"])
    choice = read("approve, edit or reject? [a/e/r] ").strip().lower()
    if choice.startswith("a"):
        return {"action": "approve"}
    if choice.startswith("r"):
        return {"action": "reject", "reason": read("reason: ").strip()}
    if choice.startswith("e"):
        return {
            "action": "edit",
            "cause_type": read("cause type: ").strip(),
            "object": read("object (blank for none): ").strip() or None,
            "owners": [
                o.strip() for o in read("owners, comma-separated: ").split(",") if o.strip()
            ],
            "cause_id": read("cause id: ").strip(),
            "reason": read("reason: ").strip(),
        }
    return {"action": choice}  # refused by the graph, which asks again


def _investigate(args: argparse.Namespace) -> int:
    if not args.no_env:
        load_env()
    request = _request(args)
    if isinstance(request, str):
        return _fail(request)
    config, alert, db_path, context_dir = request
    run_id = f"{alert.metric}_{alert.week_start}_{args.mode}_r{args.run_index}"
    runs = paths.data_dir() / "runs"
    max_usd = args.max_usd or float(os.environ.get("MAX_USD_PER_RUN", "0.15"))
    prices = load_prices()
    if args.escalate_model and args.escalate_model not in prices:
        return _fail(f"unknown model {args.escalate_model}; add it to semantic/models.yaml")
    budget = Budget(max_usd)  # one budget for both models (D-053)

    def client(model: str) -> OpenAIClient:
        cache = paths.data_dir() / "llm_cache"
        return OpenAIClient(model, prices[model], cache, args.run_index, budget)

    try:
        llm = client(args.model)
        big = client(args.escalate_model) if args.escalate_model else None
    except ModelUnavailable as error:
        return _fail(str(error))
    tracer = Tracer(runs / config.dataset / "traces" / f"{run_id}.jsonl")
    approve = None if args.auto_approve else ask
    with open_context(db_path, config, context_dir, paths.dashboards_dir(config.dataset)) as ctx:
        inv = investigate(
            alert, ctx, llm, args.mode, approve, tracer, runs, None, run_id, escalate_llm=big
        )
    print(inv.answer.text)
    print(f"review: {inv.review.action}; saved {runs / config.dataset / f'{run_id}.json'}")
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
    run.add_argument(
        "--week",
        required=True,
        help="the Monday of the alert week (or the day, for daily data), YYYY-MM-DD",
    )
    run.add_argument("--config", type=Path, help="dataset folder (default: semantic/<dataset>)")
    run.add_argument("--db", type=Path, help="database file (default: the base database)")
    run.add_argument("--context", type=Path, help="company context folder (default: the base one)")
    run.add_argument("--out", type=Path, help="where to save the run (default: the data folder)")
    run.set_defaults(handler=_run)

    inv = commands.add_parser("investigate", help="investigate one alert with the agent")
    inv.add_argument("--dataset", required=True)
    inv.add_argument("--metric", required=True)
    inv.add_argument(
        "--week",
        required=True,
        help="the Monday of the alert week (or the day, for daily data), YYYY-MM-DD",
    )
    inv.add_argument("--mode", choices=["agent", "ablation"], default="agent")
    inv.add_argument("--auto-approve", action="store_true", help="approve without asking")
    inv.add_argument("--run-index", type=int, default=0, help="which repeat (cache key)")
    inv.add_argument("--model", default=DEFAULT_MODEL)
    inv.add_argument(
        "--escalate-model", help="redo a run that hit the step limit on this model (D-053)"
    )
    inv.add_argument("--max-usd", type=float, help="budget (default: MAX_USD_PER_RUN)")
    inv.add_argument("--config", type=Path, help="dataset folder (default: semantic/<dataset>)")
    inv.add_argument("--db", type=Path, help="database file (default: the base database)")
    inv.add_argument("--context", type=Path, help="company context folder (default: the base one)")
    inv.add_argument("--no-env", action="store_true", help="do not read .env")
    inv.set_defaults(handler=_investigate)

    args = parser.parse_args(argv)
    return args.handler(args)


if __name__ == "__main__":
    sys.exit(main())
