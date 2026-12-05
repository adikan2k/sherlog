"""The free-SQL row: a plain SQL agent, the baseline Sherlog's structure must beat (D-088).

A model with read-only, guarded SQL and the same reading material as Sherlog's model (the
alert, the move, the metric's definition, the table layout, the change-log entries in the
window, document search), and no other structure: no baseline verdict, no scan, no
hypotheses, no put-it-back test, no adjudicator. Each step it runs one SELECT, searches the
documents, or answers in B0's shape. Code routes the owner (B0's routing) and checks its
typed numbers against what it was shown (B0's validity measure, evals/validity.py).
"""

from __future__ import annotations

import json
import time
from dataclasses import dataclass
from datetime import timedelta
from typing import Literal

from pydantic import BaseModel
from sqlglot.errors import SqlglotError

from agent.changes import changes_stage
from agent.config import resolve
from agent.context import RunContext
from agent.hypothesize import CAUSE_TYPES
from agent.llm import BudgetExceeded, LLMClient, ModelUnavailable
from agent.metrics import weekly_series
from agent.reconcile import dashboard_name
from agent.record import Alert, Answer, Evidence, Investigation, ToolCall
from agent.stats import BASELINE_WEEKS, change, median
from agent.summary import DATA_RULE, cause_ids, data, rounded, schema_text
from agent.tools import call_tool
from evals.b0 import B0Reply, _owners


class FreeSqlStep(BaseModel):
    """One move: a query, a document search, or the answer."""

    action: Literal["run_sql", "search_docs", "answer"]
    select: str | None  # for run_sql: one SELECT
    query: str | None  # for search_docs
    answer: B0Reply | None  # for answer


@dataclass(frozen=True)
class FreeSqlLimits:
    max_steps: int = 12
    max_sql: int = 12
    max_search: int = 2  # served searches use no step, as for Sherlog (D-058)
    seconds: float = 300.0  # the whole run


def _move(ctx: RunContext, alert: Alert) -> tuple[str, list[float]]:
    """This period's value, the median of the 4 before, and the change, as an alert states it."""
    m = ctx.config.metrics[alert.metric]
    first = alert.week_start - timedelta(weeks=BASELINE_WEEKS)
    total, _ = weekly_series(ctx.con, m, first, alert.week_start, ctx.period)
    before = [
        total[w].value
        for w in (first + timedelta(weeks=i) for i in range(BASELINE_WEEKS))
        if w in total and total[w].value is not None
    ]
    now = total[alert.week_start].value if alert.week_start in total else None
    if now is None or not before:
        return "The move: not available.", []
    base = median(before)
    moved = change(now, base, m.change_as) if base else None
    numbers = [now, base] + ([moved] if moved is not None else [])
    shown = "n/a" if moved is None else f"{moved:+.4f} ({m.change_as})"
    return f"The move: value {now:.6g}, median of the 4 before {base:.6g}, change {shown}.", [
        float(n) for n in numbers
    ]


def facts(ctx: RunContext, alert: Alert, inv: Investigation) -> tuple[str, list[float]]:
    """The fixed part of the prompt, and the numbers in it (the move's)."""
    m = ctx.config.metrics[alert.metric]
    week = alert.week_start
    head = (
        f"Alert: {m.name} ({m.kind} over {m.source}, built from {', '.join(m.depends_on)}) "
        f"{ctx.period.t('alert_head', start=week)}. Dimensions: {', '.join(m.dimensions)}."
    )
    lines = [head]
    events = [e for e in ctx.events if e.start <= ctx.period.end(week) and e.end >= week]
    if events:  # real calendar config, not untrusted text (D-048)
        lines.append(
            ctx.period.t("events_now")
            + "; ".join(f"{e.name} ({e.start} to {e.end})" for e in events)
            + "."
        )
    move, numbers = _move(ctx, alert)
    lines.append(move)
    d = resolve(m, week)
    lines.append(
        f"Definition in force (version {d.version}): date column {d.date_column}, numerator "
        f"{d.numerator}, denominator {d.denominator or 'none'}, filter {d.filter or 'none'}."
    )
    if m.versions:
        lines.append(
            "Definition versions: "
            + "; ".join(f"version {v.version} from {v.valid_from}" for v in m.versions)
            + "."
        )
    lines.append(f"Tables and views you may read:\n{schema_text(ctx)}")
    lines.append(
        "An answer's object is the table for a pipeline data bug (one of: "
        f"{', '.join(sorted(ctx.config.tables))}), the dashboard for a dashboard bug, the "
        f"metric ({m.name}) for a definition change, otherwise null."
    )
    board = ctx.dashboards_dir / f"{m.name}.sql" if ctx.dashboards_dir else None
    if (
        board is not None and board.is_file()
    ):  # Sherlog sees its numbers via tools; this row, its query
        lines.append(
            f"The dashboard {dashboard_name(ctx, m.name)} shows this metric with this query "
            "({start} and {end} are filled in when it runs):"
        )
        lines.append(data(board.read_text(encoding="utf-8").strip()))
    if inv.changes:
        lines.append("Change-log entries near the date (simulated log). " + DATA_RULE)
        lines.append(
            data(
                "\n".join(
                    f"{c.id} {c.date} {c.kind} {c.object} (team {c.team}): {c.summary}"
                    for c in inv.changes
                )
            )
        )
    else:
        lines.append("Change log: no entries near the date.")
    ids = "\n".join(f"- {k}: {v}" for k, v in cause_ids().items())
    lines.append(f"Cause types: {', '.join(CAUSE_TYPES)}.\nCause ids:\n{ids}")
    return "\n".join(lines), numbers


def _system(limits: FreeSqlLimits) -> str:
    return (
        "You are an on-call business analyst. A metric moved. Find out why with read-only "
        "SQL, then answer. Each step choose one action: run_sql (give one SELECT in select), "
        "search_docs (give a query), or answer (the cause type, its object where the type has "
        "one, up to three dimension/segment pairs best first, a cause id from the list, for a "
        "rate whether the change is mix or within, and two to four sentences for the owning "
        "team). Pairs use the metric's dimension names. Numbers in your answer must come from "
        f"query results or the facts given. Limits: {limits.max_steps} steps, "
        f"{limits.max_sql} queries, {limits.max_search} searches (which use no step); a "
        "repeated identical query is refused. " + DATA_RULE
    )


def _shown(summary: dict) -> str:
    """A result as the model sees it: floats to 6 significant digits, because DuckDB's
    parallel sums differ in the last digits from run to run (D-052) and a prompt must not."""
    return json.dumps(rounded(summary), default=str)


def _refuse(inv: Investigation, step: int, tool: str, args: dict, reason: str):
    call = ToolCall(step=step, tool=tool, args=args, evidence_id=None, error=reason)
    return inv.model_copy(update={"tool_calls": [*inv.tool_calls, call]}), call


def _answer(reply: B0Reply | None, ctx: RunContext, alert: Alert) -> Answer:
    if reply is None:  # the money or the model ran out: abstain
        return Answer(
            cause_type=None,
            object=None,
            pairs=[],
            cause_id=None,
            mechanism=None,
            owners=[],
            confidence="medium",
            text=None,
        )
    return Answer(
        cause_type=reply.cause_type,
        object=reply.object,
        pairs=reply.pairs,
        cause_id=reply.cause_id if reply.cause_id in cause_ids() else "unknown",
        mechanism=reply.mechanism
        if reply.cause_type in ("internal_business_change", "external_event")
        else None,
        owners=_owners(reply, ctx, alert),
        confidence="medium",
        text=reply.text,
    )


def run_free_sql(
    alert: Alert,
    ctx: RunContext,
    llm: LLMClient,
    limits: FreeSqlLimits = FreeSqlLimits(),
    clock=time.monotonic,
) -> Investigation:
    start = clock()
    inv = changes_stage(Investigation(dataset=ctx.config.dataset, alert=alert), ctx)
    fixed, numbers = facts(ctx, alert, inv)
    inv = inv.model_copy(
        update={
            "evidence": {
                "ev-move": Evidence(label="the move shown", queries=[], result={"values": numbers})
            }
        }
    )
    system = _system(limits)
    transcript: list[str] = []
    seen: set[str] = set()
    steps = searches = queries = 0
    reply: B0Reply | None = None
    forced = False

    def user() -> str:
        done = "\n".join(transcript) if transcript else "(none yet)"
        return f"{fixed}\n\nYour steps so far:\n{done}"

    while True:
        if steps >= limits.max_steps or clock() - start >= limits.seconds:
            forced = True
            break
        try:
            move = llm.complete(FreeSqlStep, system, user(), step="free_sql")
        except (BudgetExceeded, ModelUnavailable):
            break
        if move.action == "answer" and move.answer is not None:
            steps += 1
            reply = move.answer
            break
        n = steps + 1
        if move.action == "search_docs":
            args = {"query": move.query or ""}
            if searches >= limits.max_search:
                inv, call = _refuse(
                    inv, n, "search_docs", args, f"search limit of {limits.max_search} reached"
                )
            elif not move.query:
                inv, call = _refuse(inv, n, "search_docs", args, "search_docs needs a query")
            else:
                inv, call, summary = call_tool(inv, ctx, "search_docs", args, n)
                if summary is not None:
                    searches += 1
                    transcript.append(f"search_docs {move.query!r}: {data(_shown(summary))}")
                    continue  # a served search uses no step
        elif move.action == "run_sql":
            args = {"select": move.select or ""}
            key = " ".join((move.select or "").split()).lower()
            if not move.select:
                inv, call = _refuse(inv, n, "run_sql", args, "run_sql needs a select")
            elif key in seen:
                inv, call = _refuse(inv, n, "run_sql", args, "a repeated identical query: refused")
            elif queries >= limits.max_sql:
                inv, call = _refuse(
                    inv, n, "run_sql", args, f"query limit of {limits.max_sql} reached"
                )
            else:
                seen.add(key)
                queries += 1
                try:
                    inv, call, summary = call_tool(inv, ctx, "run_sql", args, n)
                except SqlglotError as err:  # a tokenizer error the guard lets through
                    inv, call = _refuse(inv, n, "run_sql", args, f"unreadable SQL: {err}")
                    summary = None
                if summary is not None:
                    steps += 1
                    transcript.append(f"{n}. run_sql {move.select}\n{data(_shown(summary))}")
                    continue
        else:  # "answer" with no answer given
            inv, call = _refuse(inv, n, "answer", {}, "answer needs the answer fields")
        steps += 1
        transcript.append(f"{n}. {move.action} refused: {call.error}")

    if forced:
        try:
            reply = llm.complete(B0Reply, system, user() + "\n\nAnswer now.", step="free_sql_final")
        except (BudgetExceeded, ModelUnavailable):
            reply = None
    stop = "answered" if reply is not None and not forced else ("limit" if forced else "abstained")
    return inv.model_copy(
        update={"answer": _answer(reply, ctx, alert), "loop_steps": steps, "stop_reason": stop}
    )
