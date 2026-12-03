"""The replay command (D-082, spec 5.4).

    uv run python -m replay --dataset <name> --reset [--start D --end D] [--speed 60]
        [--model off|on] [--max-usd 1.00] [--skip-day D] [--double-day D]
    uv run python -m replay --dataset <name> --run r001      (resume a stopped run)

`--model on` needs SHERLOG_ALLOW_API=1. Ctrl+C stops; the day in progress is redone when
the run is resumed.
"""

from __future__ import annotations

import argparse
import os
import sys
from datetime import date

import duckdb

from agent import paths
from agent.cli import DEFAULT_MODEL
from agent.env import load_env
from agent.llm import Budget, ModelUnavailable, OpenAIClient, load_prices
from agent.load import LoadError
from replay.run import Settings, new_run, run_days, where
from replay.state import ReplayState


def _fail(message: str) -> int:
    print(f"error: {message}", file=sys.stderr)
    return 2


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m replay")
    parser.add_argument("--dataset", required=True)
    which = parser.add_mutually_exclusive_group(required=True)
    which.add_argument("--reset", action="store_true", help="start a new run (new run id)")
    which.add_argument("--run", help="resume this run, for example r001")
    parser.add_argument("--start", type=date.fromisoformat, default=date(2022, 12, 1))
    parser.add_argument("--end", type=date.fromisoformat, default=date(2023, 1, 10))
    parser.add_argument("--speed", type=float, default=60.0, help="seconds per day; 0: no wait")
    parser.add_argument("--model", choices=["off", "on"], default="off")
    parser.add_argument("--max-usd", type=float, default=1.0, help="for the whole run")
    parser.add_argument("--skip-day", type=date.fromisoformat, action="append", default=[])
    parser.add_argument("--double-day", type=date.fromisoformat, action="append", default=[])
    parser.add_argument("--no-env", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    if not args.no_env:
        load_env()

    if args.reset:
        settings = Settings(
            dataset=args.dataset,
            start=args.start,
            end=args.end,
            speed=args.speed,
            model_on=args.model == "on",
            max_usd=args.max_usd,
            per_investigation_usd=float(os.environ.get("MAX_USD_PER_RUN", "0.15")),
            skip_days=args.skip_day,
            double_days=args.double_day,
        )
    else:
        state_file = where(Settings(dataset=args.dataset, start=args.start, end=args.end), args.run)
        state_file = state_file.work / "state.json"
        if not state_file.is_file():
            return _fail(f"no run {args.run} for {args.dataset}; start one with --reset")
        state = ReplayState.load(state_file)
        settings = Settings.model_validate(state.settings)
    if settings.model_on and os.environ.get("SHERLOG_ALLOW_API") != "1":
        return _fail("--model on makes real API calls; set SHERLOG_ALLOW_API=1 for this command")

    prices = load_prices()
    cache = paths.data_dir() / "llm_cache"

    def llm_factory(budget: Budget) -> OpenAIClient:
        return OpenAIClient(DEFAULT_MODEL, prices[DEFAULT_MODEL], cache, 0, budget)

    if args.reset:
        try:
            state = new_run(settings)
        except (LoadError, ValueError, OSError, duckdb.Error) as error:
            return _fail(str(error).splitlines()[0])
        print(f"run {state.run_id}: history landed up to the day before {settings.start}")
    try:
        state = run_days(state, settings, llm_factory)
    except KeyboardInterrupt:
        print(f"stopped; resume with --run {state.run_id}")
        return 130
    except ModelUnavailable as error:
        return _fail(str(error))
    print(f"run {state.run_id} done; saved under {where(settings, state.run_id).out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
