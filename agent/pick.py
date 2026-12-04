"""Who chooses the columns to scan (D-091). Code keeps a shortlist (agent/profile.py); here
either code scans all of it, or the model picks up to MAX_PICKS from it for one alert,
before any scan, having read the alert, the metric and the change log only.

The model never sees a scan result, a number from one, or a column off the shortlist, and
what it returns is cleaned by code: unknown names and repeats go, at most MAX_PICKS stay,
and with none left the whole shortlist is scanned instead. Its reasons are kept in the
record and never reach an answer. The run on the chosen list is B1+ (run_b1) unchanged.
"""

from __future__ import annotations

import dataclasses
from typing import Literal

from pydantic import BaseModel

from agent.baseline import baseline_stage
from agent.changes import changes_stage
from agent.context import RunContext
from agent.llm import LLMClient
from agent.profile import ColumnProfile, shortlist
from agent.record import Alert, ColumnChoice, Investigation
from agent.runner import run_b1
from agent.summary import DATA_RULE, data

MAX_PICKS = 6


class NoUsableColumns(ValueError):
    """The shortlist is empty (no rows before the alert, or every column dropped): a run
    must fail loudly rather than scan nothing and report no change (final review)."""


Category = Literal[
    "acquisition", "audience", "product", "payment", "logistics", "geography", "data quality"
]


class PickedColumn(BaseModel):
    name: str
    category: Category
    reason: str  # one line: how this column could explain the move


class PickReply(BaseModel):
    columns: list[PickedColumn]


SYSTEM = f"""You are choosing which columns of a metric's table an analyst should cut the \
metric by, to find where a move came from. You see the alert, the metric's definition, the \
recent change log and the columns that may be cut. You do not see any results.

Pick up to {MAX_PICKS} columns that could explain the move. Take them only from the list of \
columns given, by their exact names. Spread them across categories (acquisition, audience, \
product, payment, logistics, geography, data quality) rather than taking several of one \
kind. A column that records a result of a change (lateness, a status) is not a cause; \
prefer columns that could hold one. Give each a one-line reason.

{DATA_RULE}"""


def with_columns(ctx: RunContext, metric: str, columns: list[str]) -> RunContext:
    """A copy of the context whose metric may be cut by `columns` only. The original
    context, its config and its metric are left as they were."""
    if not columns:
        raise NoUsableColumns(f"no column to cut {metric} by")
    m = ctx.config.metrics[metric].model_copy(update={"dimensions": list(columns)})
    config = ctx.config.model_copy(update={"metrics": {**ctx.config.metrics, metric: m}})
    return dataclasses.replace(ctx, config=config)


def _shortlist(alert: Alert, ctx: RunContext) -> list[ColumnProfile]:
    metric = ctx.config.metrics[alert.metric]
    kept = shortlist(ctx.con, metric, alert.week_start, ctx.period)
    if not kept:
        raise NoUsableColumns(f"no usable column for {metric.name} before {alert.week_start}")
    return kept


def scan_choice(alert: Alert, ctx: RunContext) -> ColumnChoice:
    """Code's choice: every shortlisted column."""
    return ColumnChoice(how="scan", columns=[p.name for p in _shortlist(alert, ctx)])


def clean_picks(reply: PickReply, allowed: list[str]) -> list[PickedColumn]:
    """The model's picks that are on the list, each once, in its order, at most MAX_PICKS."""
    kept: list[PickedColumn] = []
    for picked in reply.columns:
        if picked.name in allowed and picked.name not in {k.name for k in kept}:
            kept.append(picked)
    return kept[:MAX_PICKS]


def _user_text(inv: Investigation, ctx: RunContext, profiles: list[ColumnProfile]) -> str:
    m = ctx.config.metrics[inv.alert.metric]
    definition = f"{m.kind} of {m.numerator}"
    if m.denominator:
        definition += f" / {m.denominator}"
    definition += f", from {m.source}, placed in time by {m.date_column}"
    if m.filter:
        definition += f", where {m.filter}"
    start = inv.alert.week_start.isoformat()
    lines = [
        f"Alert: {m.name}, the {ctx.period.t('series')} period starting {start}.",
        f"Metric: {m.name} = {definition}.",
    ]
    if inv.baseline and inv.baseline.change is not None:
        direction = "rose" if inv.baseline.change > 0 else "fell"
        lines.append(f"It {direction} against its recent past.")
    lines.append("Change log entries near the alert (simulated):")
    if inv.changes:
        entries = "\n".join(f"{c.date.isoformat()} [{c.kind}] {c.summary}" for c in inv.changes)
        lines.append(data(entries))
    else:
        lines.append("none")
    lines.append("Columns that may be cut (name; distinct values; share empty; most common):")
    table = "\n".join(
        f"- {p.name}; {p.distinct}; {p.empty:.0%}; {', '.join(p.examples)}" for p in profiles
    )
    lines.append(data(table))  # the examples are values from the data: untrusted text
    return "\n".join(lines)


def choose_columns(alert: Alert, ctx: RunContext, llm: LLMClient) -> ColumnChoice:
    """The model's choice for this alert: one call, cleaned by code."""
    inv = Investigation(dataset=ctx.config.dataset, alert=alert)
    inv = changes_stage(baseline_stage(inv, ctx), ctx)
    profiles = _shortlist(alert, ctx)
    allowed = [p.name for p in profiles]
    reply = llm.complete(PickReply, SYSTEM, _user_text(inv, ctx, profiles), step="pick")
    kept = clean_picks(reply, allowed)
    if not kept:
        return ColumnChoice(how="pick", columns=allowed, fallback=True)
    return ColumnChoice(
        how="pick", columns=[k.name for k in kept], reasons={k.name: k.reason for k in kept}
    )


def run_on(alert: Alert, ctx: RunContext, choice: ColumnChoice) -> Investigation:
    """B1+ on the chosen columns, with the choice recorded."""
    inv = run_b1(alert, with_columns(ctx, alert.metric, choice.columns))
    return inv.model_copy(update={"columns": choice})
