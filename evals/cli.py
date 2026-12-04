"""Command line for the evaluation side: simulated context, planted cases, scoring.

    python -m evals.cli changelog --dataset NAME --seed N   regenerate the committed background log
    python -m evals.cli context   --dataset NAME            build the context for the untouched data
    python -m evals.cli build     --case FILE               build one planted case
    python -m evals.cli run       --case FILE               build it, then investigate it with B1
    python -m evals.cli backtest  --dataset NAME            false alarms on clean data
    python -m evals.cli events    --dataset NAME            real events and their quoted figures
    python -m evals.cli generate  --dataset NAME --split dev   seeds -> the development cases
                                  (--split heldout: once, at the freeze; prints only a count)
    python -m evals.cli score     --dataset NAME --split dev   B1 on every case -> scoreboard
    python -m evals.cli eval      --dataset NAME --split dev --rows b0,b1plus,agent,ablation
                                  (--split heldout | transfer: a sealed set's one run;
                                   --split shakeout --crash-only: did it run? D-076)
                                  --runs 3 --max-usd 10 --out FILE   the week-2 eval (real API)

Exit code 0 means it worked; exit code 2 means it could not, with one line on stderr.
"""

import argparse
import os
import sys
from datetime import date
from pathlib import Path

import duckdb
import yaml

from agent import paths
from agent.changes import BUSINESS
from agent.config import load_config
from agent.context import open_context
from agent.env import load_env
from agent.record import Pair
from agent.report import render_report, save_run
from agent.runner import run_b1
from evals.backtest import (
    backtest,
    bands_note,
    choose_bands,
    choose_k,
    choose_k_contrib,
    lead_backtest,
)
from evals.build import BuildError, build_case
from evals.events import check_events, events_summary
from evals.generate import (
    SEALED,
    GenerationError,
    Workspace,
    case_key,
    generate_cases,
    split_cases,
)
from evals.phrases import background_business, background_named
from evals.recipes import load_case, load_eval_config, save_case
from evals.runner import MODEL_ROWS, Job, crash_summary, eval_report, run_eval
from evals.score import score_case, scoreboard
from evals.simulate import background_changelog, build_context, read_jsonl, write_jsonl


def eval_config_path(dataset: str) -> Path:
    return paths.repo_root() / "evals" / "datasets" / f"{dataset}.yaml"


def cases_dir(dataset: str) -> Path:
    """Where built cases are cached. Safe to delete at any time."""
    return paths.data_dir() / dataset / "cases"


def _changelog(args: argparse.Namespace) -> int:
    config = load_config(paths.dataset_dir(args.dataset))
    src = paths.context_src_dir(args.dataset)
    owners = yaml.safe_load((src / "owners.yaml").read_text(encoding="utf-8"))
    if args.business_only:  # keep the committed technical entries as they are (D-063)
        entries = [e for e in read_jsonl(src / "changelog.jsonl") if e["kind"] != BUSINESS]
    else:
        entries = background_changelog(config, owners, seed=args.seed)
    if "dimensions" in owners:  # harmless business entries name segments (D-063)
        entries = [{k: v for k, v in e.items() if k != "id"} for e in entries]
        entries += background_business(config, owners, seed=args.seed)
        entries.sort(key=lambda e: (e["date"], e["kind"], e["object"], e["summary"]))
        entries = [{"id": f"CHG-{i:04d}", **e} for i, e in enumerate(entries, start=1)]
    write_jsonl(src / "changelog.jsonl", entries)
    print(f"wrote {len(entries)} background entries to {src / 'changelog.jsonl'}")
    return 0


def _context(args: argparse.Namespace) -> int:
    config = load_config(paths.dataset_dir(args.dataset))
    seed = args.seed or load_eval_config(eval_config_path(args.dataset)).context_seed
    db_path = paths.base_db(args.dataset)
    if not db_path.is_file():
        print(f"no database at {db_path}; run: python -m agent.cli load", file=sys.stderr)
        return 2
    out = paths.data_dir() / args.dataset / "base" / "context"
    with duckdb.connect(str(db_path), read_only=True) as con:
        build_context(con, config, paths.context_src_dir(args.dataset), out, seed=seed)
    print(f"context written to {out}")
    return 0


def _build(case_path: Path):
    case = load_case(case_path)
    config = load_config(paths.dataset_dir(case.dataset))
    eval_config = load_eval_config(eval_config_path(case.dataset))
    built = build_case(
        case,
        config,
        eval_config,
        paths.base_db(case.dataset),
        paths.context_src_dir(case.dataset),
        cases_dir(case.dataset),
    )
    return case, config, built


def _build_command(args: argparse.Namespace) -> int:
    try:
        case, _, built = _build(args.case)
    except BuildError as error:
        print(str(error), file=sys.stderr)
        return 2
    print(f"built {case.id} ({case.template}) at {built.db_path.parent}")
    return 0


def _run_command(args: argparse.Namespace) -> int:
    try:
        case, _, built = _build(args.case)
    except BuildError as error:
        print(str(error), file=sys.stderr)
        return 2
    with open_context(
        built.db_path, load_config(built.config_dir), built.context_dir, built.dashboards_dir
    ) as ctx:
        inv = run_b1(case.alert, ctx)
    out = paths.data_dir() / "runs" / case.dataset / f"{case.id}.json"
    save_run(inv, out)
    print(render_report(inv))
    where = ", ".join(f"{p.dimension} = {p.segment}" for p in case.labels.where) or "-"
    print(
        f"ANSWER KEY ({case.id}, {case.template}): {case.labels.cause_type}; where {where}; "
        f"owner {', '.join(case.labels.owner) or 'nobody'}"
    )
    print(f"saved {out}")
    return 0


def _open_base(dataset: str):
    config = load_config(paths.dataset_dir(dataset))
    context_dir = paths.data_dir() / dataset / "base" / "context"
    return open_context(paths.base_db(dataset), config, context_dir)


def _write_result(dataset: str, name: str, title: str, body: str) -> Path:
    out = paths.repo_root() / "evals" / "results" / f"{name}_{dataset}.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(f"# {title}: {dataset}\n\n{body}", encoding="utf-8")
    return out


def _backtest_command(args: argparse.Namespace) -> int:
    eval_config = load_eval_config(eval_config_path(args.dataset))
    with _open_base(args.dataset) as ctx:
        result = backtest(ctx, eval_config)
        budget = ctx.config.false_alarm_budget
    summary = result.summary()
    if getattr(args, "bands", False):
        band, scan, size, table = choose_bands(result, budget)
        body = f"{table}{chr(10)}{bands_note(band, scan, budget, size)}{chr(10)}"
        print(body)
        title = "Noise bands on clean data"
        print(f"written to {_write_result(args.dataset, 'band_backtest', title, body)}")
        return 0
    if getattr(args, "contribution", False):
        chosen, table = choose_k_contrib(result, budget=budget)
        note = (
            f"Chosen contrib_k per metric (smallest k within {budget:.0%} in every period; None = off);"
            " write them into semantic/<dataset>/metrics.yaml"
        )
        body = f"{table}{chr(10)}{note}: {chosen}{chr(10)}"
        print(body)
        title = "Contribution test on clean data"
        print(f"written to {_write_result(args.dataset, 'contribution_backtest', title, body)}")
        return 0
    if getattr(args, "claim", False):
        return _claim_backtest(args, eval_config)
    if getattr(args, "lead", False):
        return _lead_backtest(args, eval_config)
    if getattr(args, "share", False):
        chosen, table = choose_k(result, "max_share", budget=budget)
        note = (
            f"Chosen share_k per metric (smallest k within {budget:.0%} in every period; None = off);"
            " write them into semantic/<dataset>/metrics.yaml"
        )
        body = f"{table}{chr(10)}{note}: {chosen}{chr(10)}"
        print(body)
        title = "Share-shift test on clean data"
        print(f"written to {_write_result(args.dataset, 'share_backtest', title, body)}")
        return 0
    print(summary)
    print(
        f"written to {_write_result(args.dataset, 'backtest', 'Backtest on clean data', summary)}"
    )
    return 0


def _claim_backtest(args: argparse.Namespace, eval_config) -> int:
    """claim_k per metric (D-064): clean weeks with a harmless business entry in the window."""
    config = load_config(paths.dataset_dir(args.dataset))
    src = paths.context_src_dir(args.dataset)
    owners = yaml.safe_load((src / "owners.yaml").read_text(encoding="utf-8"))
    named = [
        (date.fromisoformat(day), text, Pair(dimension=d, segment=s))
        for day, text, d, s in background_named(config, owners, seed=eval_config.context_seed)
    ]
    with _open_base(args.dataset) as ctx:
        result = backtest(ctx, eval_config, with_checks=False, business=named)
    chosen, table = choose_k(
        result, "max_claim", among_present=True, budget=config.false_alarm_budget
    )
    worst, worst_table = choose_k(
        result, "worst_claim", among_present=True, budget=config.false_alarm_budget
    )
    body = (
        f"Weeks counted: clean weeks with at least one harmless business entry in the "
        f"window.{chr(10)}{chr(10)}{table}{chr(10)}Chosen claim_k per metric (the entry read "
        f"right; None = off): {chosen}{chr(10)}{chr(10)}Worst case, for comparison (any "
        f"segment of the named dimension):{chr(10)}{chr(10)}{worst_table}{chr(10)}"
        f"Worst-case k: {worst}{chr(10)}"
    )
    print(body)
    title = "Claim test on clean data"
    print(f"written to {_write_result(args.dataset, 'claim_backtest', title, body)}")
    return 0


def _lead_backtest(args: argparse.Namespace, eval_config) -> int:
    """lead_k per metric (D-071): every judged segment of every clean week, as if named."""
    with _open_base(args.dataset) as ctx:
        result = lead_backtest(ctx, eval_config)
        budget = ctx.config.false_alarm_budget
    chosen, table = choose_k(result, "lead_stat", budget=budget)
    weeks: dict[tuple[str, str], set] = {}
    for r in result.rows:
        if r.excluded_reason is None:
            weeks.setdefault((r.metric, r.period), set()).add(r.week)
    counts = chr(10).join(
        f"| {metric} | {period} | {len(ws)} |" for (metric, period), ws in sorted(weeks.items())
    )
    body = (
        f"Rows counted: every judged segment (5% share or more) of every clean week, as if a "
        f"written entry named it; a row is a false alarm when its lead_stat reaches k and "
        f"putting it back closes at least half of the total's move.{chr(10)}{chr(10)}"
        f"{table}{chr(10)}Weeks behind each period's segment rows (M5: a plateau period "
        f"is short):{chr(10)}{chr(10)}| metric | period | weeks |{chr(10)}|---|---|---|"
        f"{chr(10)}{counts}{chr(10)}{chr(10)}Chosen lead_k per metric (None = off; switched "
        f"on only below the metric's claim_k, D-071): {chosen}{chr(10)}"
    )
    print(body)
    title = "Lead test on clean data"
    print(f"written to {_write_result(args.dataset, 'lead_backtest', title, body)}")
    return 0


def _events_command(args: argparse.Namespace) -> int:
    eval_config = load_eval_config(eval_config_path(args.dataset))
    with _open_base(args.dataset) as ctx:
        summary = events_summary(check_events(ctx, eval_config))
    print(summary)
    print(f"written to {_write_result(args.dataset, 'events', 'Real-event check', summary)}")
    return 0


SPLITS = [
    "dev",
    "heldout",
    "shakeout",
    "transfer",
    "v2_shakeout",
    "v2",
    "v3_shakeout",
    "v3",
    "v4_shakeout",
    "v4",
]


def already_sealed(split: str, cases_root: Path) -> bool:
    """A sealed split that already holds cases: it is generated once (D-073, D-076)."""
    return split in SEALED and any((cases_root / split).glob("*.yaml"))


def open_case_keys(cases_root: Path, dataset: str) -> set[tuple]:
    """The `case_key` of every case of this dataset in an open split (dev, the shake-outs):
    a sealed split may copy none of them (F-022; the final review of D-076, issue 4)."""
    keys = set()
    for split in ("dev", "shakeout", "v2_shakeout", "v3_shakeout", "v4_shakeout"):
        for path in sorted((cases_root / split).glob("*.yaml")):
            c = load_case(path)
            if c.dataset == dataset:
                keys.add(case_key(c.template, c.alert, c.params))
    return keys


def _generate_command(args: argparse.Namespace) -> int:
    cases_root = paths.repo_root() / "evals" / "cases"
    folder = cases_root / args.split
    if already_sealed(args.split, cases_root):
        print(f"{args.split} cases already exist; they are generated once", file=sys.stderr)
        return 2
    config = load_config(paths.dataset_dir(args.dataset))
    eval_config = load_eval_config(eval_config_path(args.dataset))
    src = paths.context_src_dir(args.dataset)
    ws = Workspace(
        config=config,
        eval_config=eval_config,
        owners=yaml.safe_load((src / "owners.yaml").read_text(encoding="utf-8")),
        base_db=paths.base_db(args.dataset),
        context_src=src,
        out_root=cases_dir(args.dataset),
    )
    try:
        if args.split == "dev":
            plan = [(step["template"], step["count"]) for step in eval_config.dev_plan]
            cases = generate_cases("dev", eval_config.dev_seed, plan, ws)
        else:  # its own seed and plan; never a copy of one of this dataset's open cases
            cases = split_cases(args.split, ws, open_case_keys(cases_root, args.dataset))
    except GenerationError as error:
        print(str(error), file=sys.stderr)
        return 2
    if args.split in SEALED:  # sealed: nothing but the count (DESIGN 5.2)
        for case in cases:
            save_case(case, folder / f"{case.id}.yaml")
        print(f"{len(cases)} {args.split} cases written to {folder}")
        return 0
    for case in cases:
        save_case(case, folder / f"{case.id}.yaml")
        print(
            f"{case.id}  {case.template:<16} {case.alert.metric:<18} {case.alert.week_start}  "
            f"redraws {case.redraws:>2}  {case.params}"
        )
    return 0


def _score_command(args: argparse.Namespace) -> int:
    folder = paths.repo_root() / "evals" / "cases" / args.split
    files = sorted(folder.glob("*.yaml"))
    if not files:
        print(f"no cases in {folder}; run: python -m evals.cli generate", file=sys.stderr)
        return 2
    scores = []
    for path in files:
        try:
            case, _, built = _build(path)
        except BuildError as error:
            print(str(error), file=sys.stderr)
            return 2
        if case.dataset != args.dataset:
            continue
        with open_context(
            built.db_path, load_config(built.config_dir), built.context_dir, built.dashboards_dir
        ) as ctx:
            inv = run_b1(case.alert, ctx)
        save_run(inv, paths.data_dir() / "runs" / case.dataset / f"{case.id}.json")
        scores.append(score_case(case, inv))
    board = scoreboard(scores)
    print(board)
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        title = f"# B1 scoreboard: {args.dataset}, {args.split} cases\n\n"
        args.out.write_text(title + board, encoding="utf-8")
        print(f"written to {args.out}")
    return 0


ROWS = [
    "b0",
    "b1plus",
    "adtributor",
    "agent",
    "ablation",
    "cascade",
    "escalating",
    "b2",
    "b1plus_lead",
    "free_sql",
    "b1plus_scan",  # D-091: asked for by name, so older commands cost what they did
    "b1plus_pick",
    "agent_pick",
]
DEFAULT_ROWS = [r for r in ROWS if r not in ("b1plus_scan", "b1plus_pick", "agent_pick")]


def _eval_command(args: argparse.Namespace) -> int:
    load_env()
    rows = [r.strip() for r in args.rows.split(",") if r.strip()]
    unknown = [r for r in rows if r not in ROWS]
    if unknown:
        print(
            f"unknown row(s) {', '.join(unknown)}; choose from {', '.join(ROWS)}", file=sys.stderr
        )
        return 2
    if args.cache_only and (args.split != "dev" or args.crash_only or args.escalate_model):
        print(
            f"--cache-only is for the dev split alone (not {args.split}), without --crash-only "
            "or --escalate-model (D-080)",
            file=sys.stderr,
        )
        return 2
    api_on = args.cache_only or os.environ.get("SHERLOG_ALLOW_API") == "1"
    if any(r in MODEL_ROWS for r in rows) and not api_on:
        print(
            "model rows make real API calls; set SHERLOG_ALLOW_API=1 for this run", file=sys.stderr
        )
        return 2
    if ("escalating" in rows) != bool(args.escalate_model):
        print("the escalating row and --escalate-model go together (D-053)", file=sys.stderr)
        return 2
    folder = paths.repo_root() / "evals" / "cases" / args.split
    files = sorted(folder.glob("*.yaml"))
    if args.cases:  # a fixed slice of cases (D-088)
        wanted = [c.strip() for c in args.cases.split(",") if c.strip()]
        missing = sorted(set(wanted) - {p.stem for p in files})
        if missing:
            print(f"no such case(s) in {folder}: {', '.join(missing)}", file=sys.stderr)
            return 2
        files = [p for p in files if p.stem in wanted]
    jobs = []
    for path in files:
        try:
            case, _, built = _build(path)
        except BuildError as error:
            print(str(error), file=sys.stderr)
            return 2
        if case.dataset == args.dataset:
            jobs.append(
                Job(
                    case=case,
                    open=lambda b=built: open_context(
                        b.db_path, load_config(b.config_dir), b.context_dir, b.dashboards_dir
                    ),
                )
            )
    if not jobs:
        print(f"no {args.dataset} cases in {folder}", file=sys.stderr)
        return 2
    per_run = args.per_run_usd or float(os.environ.get("MAX_USD_PER_RUN", "0.15"))
    result = run_eval(
        jobs,
        rows,
        args.runs,
        args.max_usd,
        per_run,
        args.model,
        escalate_model=args.escalate_model,
        workers=args.workers,
        cache_only=args.cache_only,
    )
    if args.crash_only:  # the shake-out (D-076): did it run? No answer or score is shown
        print(crash_summary(result))
        return 1 if any(s.error for s in result.scores) or result.stopped else 0
    title = f"# Eval: {args.dataset}, {args.split} cases, model {args.model}"
    if args.cache_only:
        misses = sum(1 for s in result.scores if (s.error or "").startswith("ReplayMiss"))
        title += f" (saved replies only; {misses} missing)"
    if args.escalate_model:
        title += f" (escalating to {args.escalate_model} at the step limit)"
    report = title + "\n\n" + eval_report(result)
    print(report)
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(report, encoding="utf-8")
        print(f"written to {args.out}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m evals.cli")
    commands = parser.add_subparsers(dest="command", required=True)

    changelog = commands.add_parser("changelog", help="regenerate the background change log")
    changelog.add_argument("--dataset", required=True)
    changelog.add_argument("--seed", type=int, required=True)
    changelog.add_argument(
        "--business-only",
        action="store_true",
        help="keep the committed technical entries; (re)write only the business ones (D-063)",
    )
    changelog.set_defaults(handler=_changelog)

    context = commands.add_parser("context", help="build the context for the untouched data")
    context.add_argument("--dataset", required=True)
    context.add_argument("--seed", type=int, help="default: context_seed in the eval config")
    context.set_defaults(handler=_context)

    build = commands.add_parser("build", help="build one planted case")
    build.add_argument("--case", type=Path, required=True)
    build.set_defaults(handler=_build_command)

    run = commands.add_parser("run", help="build a planted case and investigate it with B1")
    run.add_argument("--case", type=Path, required=True)
    run.set_defaults(handler=_run_command)

    for name, handler, help_text in (
        ("backtest", _backtest_command, "false alarms of the band and checks on clean data"),
        ("events", _events_command, "the real events and their quoted figures"),
    ):
        command = commands.add_parser(name, help=help_text)
        command.add_argument("--dataset", required=True)
        if name == "backtest":
            command.add_argument(
                "--bands",
                action="store_true",
                help="choose the noise bands on clean data within the dataset's budget (D-080)",
            )
            command.add_argument(
                "--contribution",
                action="store_true",
                help="calibrate the contribution test's k on clean data (D-045)",
            )
            command.add_argument(
                "--share",
                action="store_true",
                help="calibrate the share-shift test's k on clean data (D-057)",
            )
            command.add_argument(
                "--claim",
                action="store_true",
                help="calibrate the claim test's k on clean data (D-064)",
            )
            command.add_argument(
                "--lead",
                action="store_true",
                help="calibrate the lead test's k on clean data (D-071)",
            )
        command.set_defaults(handler=handler)

    generate = commands.add_parser("generate", help="generate the development cases from seeds")
    generate.add_argument("--dataset", required=True)
    generate.add_argument("--split", choices=SPLITS, required=True)
    generate.set_defaults(handler=_generate_command)

    score = commands.add_parser("score", help="run B1 on every case and print the scoreboard")
    score.add_argument("--dataset", required=True)
    score.add_argument("--split", choices=["dev"], required=True)
    score.add_argument("--out", type=Path, help="also write the scoreboard to this file")
    score.set_defaults(handler=_score_command)

    ev = commands.add_parser("eval", help="every row on every case, with intervals (real API)")
    ev.add_argument("--dataset", required=True)
    ev.add_argument("--split", choices=SPLITS, required=True)
    ev.add_argument(
        "--crash-only",
        action="store_true",
        help="print only run and error counts per row; no report, no score (D-076)",
    )
    ev.add_argument(
        "--cache-only",
        action="store_true",
        help="saved model replies only: a missing one is an error, nothing is sent (D-080)",
    )
    ev.add_argument("--rows", default=",".join(DEFAULT_ROWS))
    ev.add_argument("--cases", help="only these case ids, comma-separated (D-088)")
    ev.add_argument("--runs", type=int, default=3)
    ev.add_argument("--max-usd", type=float, required=True, help="total budget for the eval")
    ev.add_argument(
        "--per-run-usd", type=float, help="per investigation (default: MAX_USD_PER_RUN)"
    )
    ev.add_argument("--model", default="gpt-6-luna")
    ev.add_argument("--workers", type=int, default=1, help="investigations run at once (D-060)")
    ev.add_argument(
        "--escalate-model", help="the escalating row's model after a step-limit stop (D-053)"
    )
    ev.add_argument("--out", type=Path, help="also write the report to this file")
    ev.set_defaults(handler=_eval_command)

    args = parser.parse_args(argv)
    return args.handler(args)


if __name__ == "__main__":
    sys.exit(main())
