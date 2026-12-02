"""B0: the "trust the model" baseline (DESIGN-WEEK2 7, decision D-038).

One model call. It sees the schema, a table of the metric's total and every segment
holding at least 5%, for the alert week and the 4 before, and the valid cause types
and ids. It answers; code routes from its answer. Its numbers are not re-run: only
evals/validity.py checks them against the table it was shown.
"""

from datetime import timedelta
from typing import Literal

from pydantic import BaseModel, field_validator

from agent.context import RunContext
from agent.hypothesize import CAUSE_TYPES
from agent.llm import LLMClient
from agent.metrics import weekly_segments, weekly_series
from agent.record import Alert, Answer, CauseType, Evidence, Investigation, Pair
from agent.route import _lookup, load_owners
from agent.stats import BASELINE_WEEKS, change, median
from agent.summary import cause_ids, schema_text

MIN_SHARE = 0.05
MAX_PAIRS = 3


class B0Reply(BaseModel):
    cause_type: CauseType | None
    object: str | None
    pairs: list[Pair]
    cause_id: str
    mechanism: Literal["within", "mix"] | None = None  # for a rate: mix or within
    text: str

    @field_validator("pairs")
    @classmethod
    def _at_most_three(cls, value):
        return value[:MAX_PAIRS]  # best first; a fourth must not fail the call (review I4)


def _table(ctx: RunContext, alert: Alert) -> tuple[str, list[float], list[str]]:
    """The weekly table as text, every number in it, and the queries behind it."""
    m = ctx.config.metrics[alert.metric]
    first = alert.week_start - timedelta(weeks=BASELINE_WEEKS)
    weeks = [first + timedelta(weeks=i) for i in range(BASELINE_WEEKS + 1)]
    total, ev = weekly_series(ctx.con, m, first, alert.week_start, ctx.period)
    rows = [("total", {w: total[w].value for w in weeks if w in total})]
    queries = list(ev.queries)
    weight = sum((total[w].den if m.kind == "ratio" else total[w].num) or 0 for w in total)
    for dimension in m.dimensions:
        segments, sev = weekly_segments(ctx.con, m, dimension, first, alert.week_start, ctx.period)
        queries += sev.queries
        for segment, series in sorted(segments.items()):
            size = sum((v.den if m.kind == "ratio" else v.num) or 0 for v in series.values())
            if weight and abs(size) / abs(weight) >= MIN_SHARE:
                rows.append(
                    (f"{dimension} = {segment}", {w: series[w].value for w in weeks if w in series})
                )

    lines = [
        "| series | " + " | ".join(str(w) for w in weeks) + f" | {ctx.period.t('b0_change')} |"
    ]
    numbers: list[float] = []
    for name, values in rows:
        cells = [values.get(w) for w in weeks]
        before = [v for v in cells[:-1] if v is not None]
        moved = (
            change(cells[-1], median(before), m.change_as)
            if cells[-1] is not None and before and median(before) != 0
            else None
        )
        numbers += [v for v in cells if v is not None] + ([moved] if moved is not None else [])
        shown = ["n/a" if v is None else f"{v:.6g}" for v in cells]
        lines.append(
            f"| {name} | "
            + " | ".join(shown)
            + f" | {'n/a' if moved is None else f'{moved:+.4f}'} |"
        )
    return "\n".join(lines), numbers, queries


def b0_summary(ctx: RunContext, alert: Alert) -> str:
    table, _, _ = _table(ctx, alert)
    ids = "\n".join(f"- {k}: {v}" for k, v in cause_ids().items())
    return (
        f"Alert: {alert.metric} {ctx.period.t('answer_when', start=alert.week_start)}.\n"
        f"Tables and views:\n{schema_text(ctx)}\n\n"
        f"{ctx.period.t('b0_table', metric=alert.metric)} and segments holding at least 5%:\n{table}\n\n"
        f"Cause types: {', '.join(CAUSE_TYPES)}.\nCause ids:\n{ids}"
    )


SYSTEM = (
    "You are an on-call business analyst. A metric moved. From the table, say what caused "
    "it: the cause type, its object (the table, dashboard or metric, where the type has one), "
    "up to three dimension/segment pairs, a cause id from the list, for a rate whether the "
    "change is mix (the blend of segments moved) or within (rates moved inside segments), "
    "and two to four sentences for the owning team."
)


def _owners(reply: B0Reply, ctx: RunContext, alert: Alert) -> list[str]:
    owners = load_owners(ctx.context_dir)
    if reply.cause_type in (None, "no_real_change"):
        return []
    section = {  # route by the cause type first (final review I7)
        "pipeline_data_bug": "tables",
        "dashboard_logic_bug": "dashboards",
        "definition_change": "metrics",
    }.get(reply.cause_type)
    if section is not None:
        if reply.object and reply.object in owners.get(section, {}):
            return [owners[section][reply.object]]
        return [_lookup(owners, "metrics", alert.metric)[0]]
    if reply.pairs:
        return [_lookup(owners, "dimensions", reply.pairs[0].dimension)[0]]
    return [_lookup(owners, "metrics", alert.metric)[0]]


def run_b0(alert: Alert, ctx: RunContext, llm: LLMClient) -> Investigation:
    summary = b0_summary(ctx, alert)
    _, numbers, queries = _table(ctx, alert)
    reply = llm.complete(B0Reply, SYSTEM, summary, step="b0")
    answer = Answer(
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
    evidence = Evidence(
        label="B0's summary table", queries=queries, result={"summary": summary, "values": numbers}
    )
    return Investigation(
        dataset=ctx.config.dataset, alert=alert, answer=answer, evidence={"ev-b0": evidence}
    )
