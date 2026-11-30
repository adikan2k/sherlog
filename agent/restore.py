"""The put-it-back test (decisions D-042, D-046).

Put the claimed segments back at their usual level and see whether the total comes
back. If it does, they explain the move; if only half way, they explain part of it;
otherwise they are a symptom or an echo of something else. It judges *which* segment
explains a move; whether there was a move at all is decided elsewhere (DESIGN-WEEK3 3.2).
"""

from datetime import timedelta
from typing import Literal

from pydantic import BaseModel

from agent.config import MetricConfig, resolve
from agent.context import RunContext
from agent.metrics import MISSING, WeekValue, _aggregates, _where
from agent.record import Evidence, Investigation, Pair
from agent.stats import BASELINE_WEEKS, change, median

WEEK = timedelta(weeks=1)
PART = 0.5  # "explains part": the restored change is at most half the observed one


class RestoreResult(BaseModel):
    observed: float | None
    restored: float | None
    baseline: float | None
    gap: float | None  # the observed change against the 4-week baseline
    restored_change: float | None
    verdict: Literal["explains", "explains_part", "does_not_explain", "cannot_run"]
    reason: str | None
    share: float | None = None  # the claimed rows' share of the total in the baseline weeks


def _literal(text: str) -> str:
    return "'" + text.replace("'", "''") + "'"


def pairs_filter(pairs: list[Pair]) -> str:
    """Rows matching any of the pairs, named the way the scan names segments. Dimensions
    must already be checked against the metric's own (they are written into the SQL)."""
    return " OR ".join(
        f"COALESCE(CAST({p.dimension} AS VARCHAR), '{MISSING}') = {_literal(p.segment)}"
        for p in pairs
    )


def restored_total(
    m: MetricConfig, observed: WeekValue, matched: WeekValue, matched_base: WeekValue
) -> float | None:
    """The total with the matched rows put back at their baseline level."""
    num = observed.num - matched.num + matched_base.num
    if m.kind != "ratio":
        return num
    den = (observed.den or 0.0) - (matched.den or 0.0) + (matched_base.den or 0.0)
    return num / den if den else None


def _total_baseline(ctx, m, base_weeks, b) -> float | None:
    """The total's numerator at its 4-week median (for a count or sum, the baseline itself)."""
    if m.kind != "ratio":
        return b.baseline
    first, last = base_weeks[-1], base_weeks[0] + WEEK
    rows = ctx.con.execute(
        f"SELECT CAST(date_trunc('week', {m.date_column}) AS DATE), {_aggregates(m)} "
        f"FROM {m.source} WHERE {_where(m, first, last)} GROUP BY 1"
    ).fetchall()
    return median([num or 0.0 for _, num, _ in rows]) if rows else None


def _cannot(inv: Investigation, reason: str) -> RestoreResult:
    b = inv.baseline
    return RestoreResult(
        observed=b.value if b else None,
        restored=None,
        baseline=b.baseline if b else None,
        gap=b.change if b else None,
        restored_change=None,
        verdict="cannot_run",
        reason=reason,
    )


def restore(
    ctx: RunContext, inv: Investigation, pairs: list[Pair]
) -> tuple[RestoreResult, Evidence]:
    week = inv.alert.week_start
    m = resolve(ctx.config.metrics[inv.alert.metric], week)
    first = week - WEEK * BASELINE_WEEKS
    seg_sql = (
        f"SELECT CAST(date_trunc('week', {m.date_column}) AS DATE) AS week_start, {_aggregates(m)} "
        f"FROM {m.source} WHERE {_where(m, first, week + WEEK)} AND ({pairs_filter(pairs)}) "
        f"GROUP BY 1 ORDER BY 1"
    )
    total_sql = f"SELECT {_aggregates(m)} FROM {m.source} WHERE {_where(m, week, week + WEEK)}"
    names = ", ".join(f"{p.dimension} = {p.segment}" for p in pairs)
    evidence = Evidence(
        label=f"put back {names} at their 4-week level",
        queries=[seg_sql, total_sql],
        function="agent.restore.restore",
    )
    b = inv.baseline
    if b is None or b.low is None or b.high is None or b.value is None or b.baseline is None:
        return _cannot(inv, "the total has no normal band yet (too little history)"), evidence

    rows = {w: (num or 0.0, den) for w, num, den in ctx.con.execute(seg_sql).fetchall()}
    base_weeks = [week - WEEK * i for i in range(1, BASELINE_WEEKS + 1)]
    if not any(w in rows for w in base_weeks):
        return _cannot(inv, f"no rows of {names} in the baseline weeks"), evidence

    def wv(num, den):
        return WeekValue(num=num, den=den, value=None)

    matched = wv(*rows.get(week, (0.0, 0.0)))
    matched_base = wv(
        median([rows.get(w, (0.0, 0.0))[0] for w in base_weeks]),
        median([rows.get(w, (0.0, 0.0))[1] or 0.0 for w in base_weeks]),
    )
    total_num, total_den = ctx.con.execute(total_sql).fetchone()
    restored = restored_total(m, wv(total_num or 0.0, total_den), matched, matched_base)
    if restored is None:
        return _cannot(inv, "the restored denominator is 0"), evidence
    if m.change_as == "relative" and b.baseline == 0:
        return _cannot(inv, "the total's baseline is 0"), evidence

    restored_change = change(restored, b.baseline, m.change_as)
    if b.low <= restored_change <= b.high:
        verdict = "explains"
    elif b.change is not None and abs(restored_change) <= PART * abs(b.change):
        verdict = "explains_part"
    else:
        verdict = "does_not_explain"
    total_base = _total_baseline(ctx, m, base_weeks, b)
    share = matched_base.num / total_base if total_base else None
    return (
        RestoreResult(
            observed=b.value,
            restored=restored,
            baseline=b.baseline,
            gap=b.change,
            restored_change=restored_change,
            verdict=verdict,
            reason=None,
            share=share,
        ),
        evidence,
    )
