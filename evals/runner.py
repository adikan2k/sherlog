"""The week-2 eval: every row on every case, scored, with intervals (decision D-039).

B1+ runs once per case; it has no model, so repeats would be identical. The model rows
(B0, the agent, the agent without its adjudicator) run `runs` times, auto-approved.
The order is repeat, then case, then row, so if the money runs out every row has
covered the same cases. Each investigation gets its own budget (MAX_USD_PER_RUN) under
one total; once the total refuses a call, the eval stops, drops the run that was cut
short, and the report says so.
"""

import statistics
import threading
import time
from collections import Counter
from collections.abc import Callable
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from contextlib import AbstractContextManager
from dataclasses import dataclass
from pathlib import Path

from agent.context import RunContext
from agent.graph import investigate
from agent.llm import (
    Budget,
    BudgetExceeded,
    LLMClient,
    ModelUnavailable,
    OpenAIClient,
    ReplayClient,
    load_prices,
)
from agent.paths import data_dir
from agent.pick import choose_columns, run_on, scan_choice, with_columns
from agent.record import Investigation
from agent.report import save_run
from agent.runner import run_b1
from agent.trace import Tracer
from evals.adtributor_row import run_adtributor
from evals.b0 import run_b0
from evals.b1plus_lead_row import run_b1plus_lead
from evals.cascade import run_cascade
from evals.free_sql import run_free_sql
from evals.recipes import Case
from evals.score import NOTES, CaseScore, score_case
from evals.stats import N_RESAMPLES, SEED, bootstrap_ci, paired_ci, per_case_means
from evals.validity import typed_validity

RULE_ROWS = ("b1plus", "adtributor", "b1plus_lead", "b1plus_scan")  # no model: run once
MODEL_ROWS = (
    "b0",
    "agent",
    "ablation",
    "cascade",
    "escalating",
    "b2",
    "free_sql",
    "b1plus_pick",
    "agent_pick",
)
NO_PROOF_ROWS = (
    *RULE_ROWS,
    "free_sql",
    "b1plus_pick",
)  # no put-it-back test: earned and lucky are n/a
COMPARE = [
    ("agent", "b1plus"),
    ("agent", "b0"),
    ("agent", "ablation"),
    ("agent", "b2"),
    ("agent", "adtributor"),
    ("agent", "b1plus_lead"),
    ("escalating", "agent"),
    ("escalating", "b1plus"),
    ("cascade", "agent"),  # D-075
    ("cascade", "b1plus"),
    ("free_sql", "agent"),  # D-088
    ("free_sql", "b0"),
    ("free_sql", "b1plus"),
    ("b1plus_pick", "b1plus_scan"),  # D-091
    ("b1plus_pick", "b1plus"),
    ("b1plus_scan", "b1plus"),
    ("agent_pick", "b1plus_pick"),  # D-091, reported only
]
ESCALATING = ("cascade", "escalating")  # the rows whose report gives an escalation rate
COMPARED = [
    ("cause type", "cause_type_ok"),
    ("where top 1", "where_top1"),
    ("owner", "owner_ok"),
    ("triage", "triage_ok"),  # D-074
]
KINDS = [  # D-074: each counted over the cases it applies to
    ("triage: is the number wrong?", "triage_ok"),
    ("false alarms", "false_alarm"),
    ("missed changes", "missed_change"),
    ("bug as business", "bug_as_business"),
    ("business as bug", "business_as_bug"),
]
SCORED = [
    ("cause", "cause_type_ok"),
    ("where top 1", "where_top1"),
    ("owner", "owner_ok"),
    ("why", "why_ok"),
    ("false causes", "false_cause"),
    ("abstained", "abstained"),
    ("validity", "validity"),
]


@dataclass
class Job:
    case: Case
    open: Callable[[], AbstractContextManager[RunContext]]


class RunScore(CaseScore):
    row: str
    run_index: int
    usd: float
    seconds: float
    steps: int
    sql_count: int
    validity: float | None
    cached_calls: int = 0  # model replies served from the cache: cost kept, latency not real
    error: str | None = None  # an unforeseen failure; the run is scored as an abstention
    escalated: bool = False  # cascade: handed to the full agent; escalating: to the big model


@dataclass
class EvalResult:
    scores: list[RunScore]
    stopped: str | None
    rows: list[str]
    runs: int
    spent: float


def _validity(row: str, inv: Investigation) -> float | None:
    text = inv.answer.text if inv.answer and inv.answer.text else ""
    if row in (
        "agent",
        "escalating",
        "b2",
        "agent_pick",
    ):  # None when nothing was cited: an abstention proves nothing
        a = inv.adjudication
        return a.validity if a is not None and a.rerun else None
    if row == "b0" and "ev-b0" in inv.evidence:
        return typed_validity(text, [inv.evidence["ev-b0"].result["values"]])
    if row == "free_sql" and "ev-move" in inv.evidence:  # what it was shown (D-088)
        shown = [ev.result for k, ev in inv.evidence.items() if k != "ev-move"]
        return typed_validity(text, [inv.evidence["ev-move"].result["values"], *shown])
    if row == "ablation":
        # everything the model was shown: tool results and B1+'s findings (final review I8)
        sources = [ev.result for ev in inv.evidence.values()]
        for part in (inv.baseline, inv.scan, inv.attribution, inv.reconcile):
            if part is not None:
                sources.append(part.model_dump(mode="json", exclude={"evidence"}))
        return typed_validity(text, sources)
    return None


def _run_one(row, job: Job, llm, run_index: int, runs_dir: Path, big=None) -> Investigation:
    case = job.case
    with job.open() as ctx:
        if row == "adtributor":
            return run_adtributor(case.alert, ctx)
        if row == "b1plus":
            return run_b1(case.alert, ctx)
        if row == "b1plus_lead":
            return run_b1plus_lead(case.alert, ctx)
        if row == "b0":
            return run_b0(case.alert, ctx, llm)
        run_id = f"{case.id}_{row}_r{run_index}"
        if row in ("b1plus_scan", "b1plus_pick"):  # the choice and its reasons are kept (D-091)
            choice = (
                scan_choice(case.alert, ctx)
                if row == "b1plus_scan"
                else choose_columns(case.alert, ctx, llm)
            )
            inv = run_on(case.alert, ctx, choice)
            save_run(inv, runs_dir / case.dataset / f"{run_id}.json")
            return inv
        if row == "free_sql":  # its record is kept for audit, as the agent's is (D-088)
            inv = run_free_sql(case.alert, ctx, llm)
            save_run(inv, runs_dir / case.dataset / f"{run_id}.json")
            return inv
        trace = runs_dir / case.dataset / "traces" / f"{run_id}.jsonl"
        trace.unlink(missing_ok=True)
        if row == "agent_pick":  # D-091, reported only: the agent on the model's pick
            choice = choose_columns(case.alert, ctx, llm)
            inv = investigate(
                case.alert,
                with_columns(ctx, case.alert.metric, choice.columns),
                llm,
                mode="agent",
                tracer=Tracer(trace),
                runs_dir=runs_dir,
                corrections_dir=runs_dir / "from_review",
                run_id=run_id,
            ).model_copy(update={"columns": choice})
            save_run(inv, runs_dir / case.dataset / f"{run_id}.json")  # with the choice
            return inv
        if row == "cascade":
            return run_cascade(
                case.alert,
                ctx,
                llm,
                tracer=Tracer(trace),
                runs_dir=runs_dir,
                corrections_dir=runs_dir / "from_review",
                run_id=run_id,
            )
        return investigate(
            case.alert,
            ctx,
            llm,
            mode={"ablation": "ablation", "b2": "no_retrieval"}.get(row, "agent"),
            tracer=Tracer(trace),
            runs_dir=runs_dir,
            corrections_dir=runs_dir / "from_review",
            run_id=run_id,
            escalate_llm=big,  # the escalating row only (D-053)
        )


def evaluate(
    jobs: list[Job],
    rows: list[str],
    runs: int,
    make_llm: Callable[[str, int, Budget], LLMClient],
    budget: Budget,
    runs_dir: Path,
    per_run_usd: float | None = None,
    make_escalation: Callable[[int, Budget], LLMClient] | None = None,
    workers: int = 1,
) -> EvalResult:
    if "escalating" in rows and make_escalation is None:
        raise ValueError("the escalating row needs a model to escalate to (D-053)")
    stopped = None
    log = runs_dir / "scores.jsonl"  # written as the eval goes, so a crash keeps what was done
    log.parent.mkdir(parents=True, exist_ok=True)
    log.unlink(missing_ok=True)
    plan = [(0, job, row) for row in RULE_ROWS if row in rows for job in jobs]
    plan += [
        (r, job, row) for r in range(runs) for job in jobs for row in rows if row in MODEL_ROWS
    ]
    lock = threading.Lock()

    def one(run_index: int, job: Job, row: str) -> RunScore | str:
        """Run and score one investigation; a string says the total budget refused one of
        its own calls, so it was cut short and is left out (review I4)."""
        llm = big = run_budget = None
        if row not in RULE_ROWS:
            run_budget = Budget(per_run_usd or budget.max_usd, parent=budget)
            llm = make_llm(row, run_index, run_budget)
            if row == "escalating":  # one run budget covers both models
                big = make_escalation(run_index, run_budget)
        clients = [c for c in (llm, big) if c is not None]
        started = time.perf_counter()
        error = None
        try:
            inv = _run_one(row, job, llm, run_index, runs_dir, big)
        except BudgetExceeded:
            inv = None
        except ModelUnavailable:  # B0 has no fallback: an outage is an abstention
            inv = Investigation(dataset=job.case.dataset, alert=job.case.alert)
        except Exception as err:  # noqa: BLE001 -- one unforeseen failure costs one run, not the eval
            error = f"{type(err).__name__}: {err}"
            inv = Investigation(dataset=job.case.dataset, alert=job.case.alert)
        if run_budget is not None and run_budget.refused_by_parent:
            return f"{job.case.id} {row} run {run_index}"
        if inv is None:  # this run's own cap refused its only call (B0)
            inv = Investigation(dataset=job.case.dataset, alert=job.case.alert)
        score = RunScore(
            **score_case(job.case, inv).model_dump(),
            row=row,
            run_index=run_index,
            usd=sum(u.usd for c in clients for u in c.usage),
            seconds=time.perf_counter() - started,
            steps=inv.loop_steps,
            sql_count=sum(c.tool == "run_sql" for c in inv.tool_calls),
            validity=_validity(row, inv),
            cached_calls=sum(u.cached for c in clients for u in c.usage),
            error=error,
            escalated=inv.escalated,
        )
        with lock, open(log, "a", encoding="utf-8") as f:
            f.write(score.model_dump_json() + chr(10))
        return score

    def spent() -> bool:
        return budget.exhausted or budget.spent >= budget.max_usd

    done: dict[int, RunScore] = {}
    dropped: list[str] = []
    # at most `workers` runs at once; no new model run starts once the total is spent (D-060)
    with ThreadPoolExecutor(max_workers=max(1, workers)) as pool:
        running: dict = {}
        for i, (run_index, job, row) in enumerate(plan):
            if stopped is None and row not in RULE_ROWS and spent():
                stopped = f"stopped: the ${budget.max_usd:.2f} budget was reached"
            if stopped is not None:
                break
            running[pool.submit(one, run_index, job, row)] = i
            while len(running) >= max(1, workers) or (running and i == len(plan) - 1):
                finished, _ = wait(running, return_when=FIRST_COMPLETED)
                for future in finished:
                    out = future.result()
                    if isinstance(out, str):
                        dropped.append(out)
                    else:
                        done[running[future]] = out
                    del running[future]
        for future, i in running.items():  # the runs still going when the budget ran out
            out = future.result()
            if isinstance(out, str):
                dropped.append(out)
            else:
                done[i] = out
    if dropped or stopped:  # every run cut short is named, not only the first (review I4)
        stopped = (
            f"stopped: the ${budget.max_usd:.2f} budget was reached; {len(dropped)} run(s) "
            f"cut short were left out"
            + (f" ({', '.join(sorted(dropped))})" if dropped else "")
            + "; later runs were not started"
        )
    scores = [done[i] for i in sorted(done)]  # plan order, however they finished
    log.write_text("".join(s.model_dump_json() + chr(10) for s in scores), encoding="utf-8")
    return EvalResult(scores=scores, stopped=stopped, rows=rows, runs=runs, spent=budget.spent)


def openai_factory(model: str, cache_dir: Path | None = None):
    prices = load_prices()[model]
    cache_dir = cache_dir or data_dir() / "llm_cache"

    def make(row: str, run_index: int, budget: Budget) -> LLMClient:
        return OpenAIClient(model, prices, cache_dir, run_index, budget)

    return make


def run_eval(
    jobs: list[Job],
    rows: list[str],
    runs: int,
    max_total_usd: float,
    per_run_usd: float,
    model: str,
    runs_dir: Path | None = None,
    escalate_model: str | None = None,
    workers: int = 1,
    cache_only: bool = False,
) -> EvalResult:
    """The real eval: OpenAI calls (cached), one total budget, one budget per run.

    `cache_only` (D-080) answers from saved replies alone: a prompt with none is that run's
    error, nothing is sent, and the output goes to runs/cache_only. `evaluate` rewrites the
    scores, run files and traces of its folder, and runs/eval holds the saved runs."""
    if cache_only:
        cache = data_dir() / "llm_cache"
        return evaluate(
            jobs,
            rows,
            runs,
            lambda row, run_index, budget: ReplayClient(model, cache, run_index),
            Budget(max_total_usd),
            runs_dir or data_dir() / "runs" / "cache_only",
            per_run_usd,
            workers=workers,
        )
    big = openai_factory(escalate_model) if escalate_model else None
    return evaluate(
        jobs,
        rows,
        runs,
        openai_factory(model),
        Budget(max_total_usd),
        runs_dir or data_dir() / "runs" / "eval",
        per_run_usd,
        (lambda r, b: big("escalating", r, b)) if big else None,
        workers,
    )


def _ci(values: list[float]) -> str:
    if not values:
        return "n/a"
    mean, low, high = bootstrap_ci(values)
    return f"{mean:.2f} [{low:.2f}, {high:.2f}]"


def _p95(xs: list[float]) -> float:
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(0.95 * len(xs)))] if xs else float("nan")


BUSINESS_TEMPLATES = {"segment_drop", "two_dim_drop", "mix_shift", "two_causes"}


def family(template: str, label_cause: str) -> str:
    """A case's family for the by-family table (D-059): the business changes with and
    without a written trace, red herrings, quiet weeks, and the bugs by cause type."""
    if template.endswith("_traced"):
        return "business, traced"
    if template in BUSINESS_TEMPLATES:
        return "business, no trace"
    if template == "red_herring_trace":
        return "red herring"
    if template == "nothing_happened":
        return "quiet week"
    if template in V2_FAMILIES:
        return V2_FAMILIES[template]
    return label_cause


V2_FAMILIES = {  # D-086
    "note_picks_segment": "v2: which segment",
    "note_explains": "v2: the note explains it",
    "decoy_note": "v2: decoy note",
    "quiet_loud_note": "v2: quiet week, loud note",
}


V2_KINDS = [
    ("misled by the note", "misled"),
    ("earned: right and proven", "earned"),
    ("lucky guesses (of right answers)", "lucky"),
]
PROOF_KINDS = ("earned", "lucky")


def _has_v2(rows: list[str], by_row: dict) -> bool:
    """Does the run hold v2 cases, whose report adds misled and owner by family (D-086)?"""
    return any(s.misled is not None for r in rows for s in by_row[r])


def _family_table(rows: list[str], by_row: dict) -> list[str]:
    """Cause type and where top 1, per row, as the mean over each family's cases; owner too
    on a v2 run, whose target is the owner (D-086)."""
    every = [s for r in rows for s in by_row[r]]
    families = sorted({family(s.template, s.label_cause) for s in every})
    scores = [("cause", "cause_type_ok"), ("where", "where_top1")]
    if _has_v2(rows, by_row):
        scores.append(("owner", "owner_ok"))
    head = ["family", "cases"]
    head += [f"{r} {name}" for name, _ in scores for r in rows]
    out = ["", "**By case family** (mean of each case's runs):", ""]
    out += ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    for fam in families:
        cells = [fam]
        cases = {s.case_id for s in every if family(s.template, s.label_cause) == fam}
        cells.append(str(len(cases)))
        for _, attr in scores:
            for r in rows:
                means = per_case_means([s for s in by_row[r] if s.case_id in cases], attr)
                cells.append(f"{statistics.mean(means.values()):.2f}" if means else "n/a")
        out.append("| " + " | ".join(cells) + " |")
    return out


def noticed_split(scores: list, row: str, base: str = "b1plus") -> list[str]:
    """D-086: owner correct for `row` and `base` on the cases with a planted segment, split
    by whether `base` named a cause (noticed) or said "no real change" (missed), with the
    paired difference and its 95% interval."""
    planted = {s.case_id for s in scores if s.row == base and s.earned is not None}
    noticed = {
        s.case_id
        for s in scores
        if s.row == base and s.case_id in planted and s.b1_cause not in (None, "no_real_change")
    }
    out = [
        f"| part | cases | {row} owner | {base} owner | difference [95% interval] |",
        "|---|---|---|---|---|",
    ]
    for name, cases in (("noticed", noticed), ("missed", planted - noticed)):
        a = per_case_means([s for s in scores if s.row == row and s.case_id in cases], "owner_ok")
        b = per_case_means([s for s in scores if s.row == base and s.case_id in cases], "owner_ok")
        common = sorted(set(a) & set(b))
        if not common:
            out.append(f"| {name} | 0 | n/a | n/a | n/a |")
            continue
        xs, ys = [a[c] for c in common], [b[c] for c in common]
        diff, low, high = paired_ci(xs, ys)
        out.append(
            f"| {name} | {len(common)} | {statistics.mean(xs):.2f} | {statistics.mean(ys):.2f} "
            f"| {diff:+.2f} [{low:+.2f}, {high:+.2f}] |"
        )
    return out


def crash_summary(result: EvalResult) -> str:
    """Did every run finish? Per row: runs and errors; then each distinct error once, and
    a budget stop if there was one. No answer and no score, by design: the shake-out is
    read for crashes only (D-076)."""
    rows = [r for r in result.rows if any(s.row == r for s in result.scores)]
    lines = ["| row | runs | errors |", "|---|---|---|"]
    for r in rows:
        ss = [s for s in result.scores if s.row == r]
        lines.append(f"| {r} | {len(ss)} | {sum(s.error is not None for s in ss)} |")
    errors = sorted({s.error for s in result.scores if s.error})
    lines += ["", *[f"- {e}" for e in errors]] if errors else ["", "No run raised an error."]
    if result.stopped:
        lines += ["", result.stopped]
    return "\n".join(lines) + "\n"


def _kinds_table(rows: list[str], by_row: dict) -> list[str]:
    """Triage and the error kinds (D-074), with the number of cases each is counted over."""
    kinds = KINDS + (V2_KINDS if _has_v2(rows, by_row) else [])
    out = ["", "**Error kinds and triage** (mean [95% interval] (cases counted)):", ""]
    out += [
        "| row | " + " | ".join(name for name, _ in kinds) + " |",
        "|---" * (len(kinds) + 1) + "|",
    ]
    for r in rows:
        cells = [r]
        for _, attr in kinds:
            if attr in PROOF_KINDS and r in NO_PROOF_ROWS:
                cells.append("n/a")  # no put-it-back test (D-086, D-088)
                continue
            values = list(per_case_means(by_row[r], attr).values())
            cells.append(f"{_ci(values)} ({len(values)})" if values else "n/a")
        out.append("| " + " | ".join(cells) + " |")
    return out


def _trace_table(rows: list[str], by_row: dict) -> list[str]:
    """The traced business family, split by how its entry names the segment (D-074)."""
    every = [s for r in rows for s in by_row[r] if s.trace_form]
    every = [s for s in every if family(s.template, s.label_cause) == "business, traced"]
    if not every:
        return []
    head = ["form", "cases"] + [f"{r} cause" for r in rows] + [f"{r} where" for r in rows]
    out = ["", "**Traced business changes, by how the entry names the segment**:", ""]
    out += ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    for form in sorted({s.trace_form for s in every}):
        cases = {s.case_id for s in every if s.trace_form == form}
        cells = [form, str(len(cases))]
        for attr in ("cause_type_ok", "where_top1"):
            for r in rows:
                means = per_case_means([s for s in by_row[r] if s.case_id in cases], attr)
                cells.append(f"{statistics.mean(means.values()):.2f}" if means else "n/a")
        out.append("| " + " | ".join(cells) + " |")
    return out


def _confidence_table(rows: list[str], by_row: dict) -> list[str]:
    """Cause-type accuracy by stated confidence, as run counts (D-074)."""
    body = []
    for r in rows:
        for level in ("high", "medium", "low"):
            ss = [s for s in by_row[r] if s.confidence == level]
            if ss:
                share = sum(s.cause_type_ok for s in ss) / len(ss)
                body.append(f"| {r} | {level} | {len(ss)} | {share:.2f} |")
    if not body:
        return []
    head = ["", "**Cause type by stated confidence** (runs, share correct):", ""]
    return head + ["| row | confidence | runs | cause type correct |", "|---|---|---|---|"] + body


def eval_report(result: EvalResult) -> str:
    rows = [r for r in result.rows if any(s.row == r for s in result.scores)]
    by_row = {r: [s for s in result.scores if s.row == r] for r in rows}
    header = ["row", "cases", "runs", *(name for name, _ in SCORED)]
    header += [
        "$ / investigation",
        "latency median s",
        "latency p95 s",
        "steps",
        "SQL",
        "errors",
        "escalated",
    ]
    lines = ["| " + " | ".join(header) + " |", "|---" * len(header) + "|"]
    for r in rows:
        ss = by_row[r]
        cells = [r, str(len({s.case_id for s in ss})), str(len(ss))]
        cells += [_ci(list(per_case_means(ss, attr).values())) for _, attr in SCORED]
        # latency only from runs that made every call live (final review I9)
        secs = [s.seconds for s in ss if s.cached_calls == 0 or s.row in RULE_ROWS]
        cells += [
            f"{statistics.mean(s.usd for s in ss):.4f}",
            f"{statistics.median(secs):.1f}" if secs else "n/a (cached)",
            f"{_p95(secs):.1f}" if secs else "n/a (cached)",
            f"{statistics.mean(s.steps for s in ss):.1f}",
            f"{statistics.mean(s.sql_count for s in ss):.1f}",
            str(sum(s.error is not None for s in ss)),
            f"{sum(s.escalated for s in ss) / len(ss):.0%}" if r in ESCALATING else "-",
        ]
        lines.append("| " + " | ".join(cells) + " |")

    lines += ["", "**Paired comparisons** (per-case difference, 95% interval):", ""]
    lines += ["| comparison | score | difference | claim |", "|---|---|---|---|"]
    for a, b in COMPARE:
        if a not in by_row or b not in by_row:
            continue
        for name, attr in COMPARED:
            ma, mb = per_case_means(by_row[a], attr), per_case_means(by_row[b], attr)
            common = sorted(set(ma) & set(mb))
            mean, low, high = paired_ci([ma[c] for c in common], [mb[c] for c in common])
            claim = "yes" if low > 0 or high < 0 else "no: the interval includes 0"
            lines.append(
                f"| {a} vs {b} | {name} | {mean:+.2f} [{low:+.2f}, {high:+.2f}] | {claim} |"
            )

    lines += _kinds_table(rows, by_row)
    lines += _family_table(rows, by_row)
    lines += _trace_table(rows, by_row)
    lines += _confidence_table(rows, by_row)

    runs_note = (
        f"Model rows ran {result.runs} times per case; each case's runs are averaged before the "
        f"bootstrap over cases ({N_RESAMPLES:,} resamples, seed {SEED}). B1+ ran once."
    )
    thresholds_note = (
        "Confidence thresholds (4 spreads, half the change, the 30% rule) were set on these "
        "development cases; the held-out cases will show whether they hold."
    )
    validity_note = (
        "Validity: for the agent, the share of cited evidence whose re-run matched; for B0 and "
        "the ablation, the share of typed numbers matching something the row was shown. An "
        "agent run that cited nothing has no score and is left out (D-093)."
    )
    notes = [
        *NOTES,
        runs_note,
        thresholds_note,
        validity_note,
        (
            "False causes counts only a confident named cause on a case whose cause is "
            "labelled unknown. It is not the false-alarm rate: see the error-kinds table (D-074)."
        ),
        (
            f"Total spent: ${result.spent:.2f}. Cost per investigation counts cached replies "
            "at what they cost when first made; latency counts only runs with no cached reply."
        ),
        result.stopped or "Every planned run completed.",
    ]
    lines += ["", *[f"- {n}" for n in notes], ""]

    lines += [
        "| case | template | label | " + " | ".join(rows) + " |",
        "|---" * (3 + len(rows)) + "|",
    ]
    for case_id in dict.fromkeys(s.case_id for s in result.scores):
        first = next(s for s in result.scores if s.case_id == case_id)
        cells = [case_id, first.template, first.label_cause]
        for r in rows:
            ss = [s for s in by_row[r] if s.case_id == case_id]
            if not ss:
                cells.append("-")
                continue
            said = Counter(s.b1_cause or "abstain" for s in ss).most_common(1)[0][0]
            cells.append(f"{said} {sum(s.cause_type_ok for s in ss)}/{len(ss)}")
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines) + "\n"
