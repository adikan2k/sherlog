"""The put-it-back test (decisions D-042, D-046).

Put the claimed segments back at their usual level and see whether the total comes
back. If it does, they explain the move; if only half way, they explain part of it;
otherwise they are a symptom or an echo of something else. It judges *which* segment
explains a move; whether there was a move at all is decided elsewhere (DESIGN-WEEK3 3.2).
"""

from datetime import date
from typing import Literal

from pydantic import BaseModel

from agent.config import MetricConfig, resolve
from agent.context import RunContext
from agent.metrics import MISSING, WeekValue, _aggregates, bucket, periods_where
from agent.period import WEEKLY, Period
from agent.record import Evidence, Investigation, Pair
from agent.stats import change, median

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
    rest_change: float | None = None  # how everything else moved; None when nothing else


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


def closes_half(restored_change: float | None, gap: float | None) -> bool:
    """Does putting the rows back close at least half of the total's move? (D-071)"""
    if restored_change is None or gap is None:
        return False
    return abs(restored_change) <= PART * abs(gap)


def single_restored_change(
    m: MetricConfig,
    segments: dict[str, dict[date, WeekValue]],
    name: str,
    week: date,
    total_baseline: float | None,
    period: Period = WEEKLY,
    skip: frozenset[date] = frozenset(),
) -> float | None:
    """The total's change against its baseline with one segment put back at its 4-week
    level, from the scan's own series (the segments partition the metric, MISSING
    included): the same arithmetic as `restore`, with no extra query (D-071)."""
    series = segments.get(name, {})
    base_weeks = period.comparable(week, skip=skip)
    if total_baseline is None or base_weeks is None:
        return None
    if not any(w in series for w in base_weeks):
        return None
    if m.change_as == "relative" and total_baseline == 0:
        return None
    zero = WeekValue(num=0.0, den=0.0, value=None)

    def at(s, w):
        return s.get(w, zero)

    total_now = WeekValue(
        num=sum(at(s, week).num for s in segments.values()),
        den=sum(at(s, week).den or 0.0 for s in segments.values()),
        value=None,
    )
    matched_base = WeekValue(
        num=median([at(series, w).num for w in base_weeks]),
        den=median([at(series, w).den or 0.0 for w in base_weeks]),
        value=None,
    )
    restored = restored_total(m, total_now, at(series, week), matched_base)
    if restored is None:
        return None
    return change(restored, total_baseline, m.change_as)


def _rest_change(m, week, base_weeks, totals, rows) -> float | None:
    """How the rest of the total (everything the claim does not cover) moved against its
    own 4-week median; None when nothing is left or its baseline is 0."""

    def rest(w):
        t_num, t_den = totals.get(w, (0.0, 0.0))
        s_num, s_den = rows.get(w, (0.0, 0.0))
        num, den = t_num - s_num, (t_den or 0.0) - (s_den or 0.0)
        if m.kind == "ratio":
            return num / den if den > 0 else None
        return num

    now = rest(week)
    before = [rest(w) for w in base_weeks]
    if now is None or any(v is None for v in before):
        return None
    base = median(before)
    if base == 0 or (m.kind != "ratio" and base <= 0):
        return None
    return change(now, base, m.change_as)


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
    unknown = [p.dimension for p in pairs if p.dimension not in m.dimensions]
    if unknown:  # a dimension is written into the SQL, so only the metric's own may pass
        names = ", ".join(sorted(set(unknown)))
        return _cannot(inv, f"unknown dimension {names}"), Evidence(
            label="put back: refused, unknown dimension",
            queries=[],
            function="agent.restore.restore",
        )
    base_weeks = ctx.period.comparable(week, skip=ctx.skip_weeks)
    if base_weeks is None:
        return _cannot(inv, "too little history: fewer than four usable days"), Evidence(
            label="put back: refused, too little history",
            queries=[],
            function="agent.restore.restore",
        )
    span = periods_where(m, base_weeks[-1], week, ctx.period)
    seg_sql = (
        f"SELECT {bucket(m, ctx.period)}, {_aggregates(m)} "
        f"FROM {m.source} WHERE {span} AND ({pairs_filter(pairs)}) "
        f"GROUP BY 1 ORDER BY 1"
    )
    total_sql = (
        f"SELECT {bucket(m, ctx.period)}, {_aggregates(m)} "
        f"FROM {m.source} WHERE {span} GROUP BY 1 ORDER BY 1"
    )
    names = ", ".join(f"{p.dimension} = {p.segment}" for p in pairs)
    evidence = Evidence(
        label=f"put back {names} {ctx.period.t('level')}",
        queries=[seg_sql, total_sql],
        function="agent.restore.restore",
    )
    b = inv.baseline
    if b is None or b.low is None or b.high is None or b.value is None or b.baseline is None:
        return _cannot(inv, "the total has no normal band yet (too little history)"), evidence

    rows = {w: (num or 0.0, den) for w, num, den in ctx.con.execute(seg_sql).fetchall()}
    if not any(w in rows for w in base_weeks):
        return _cannot(inv, f"no rows of {names} {ctx.period.t('no_rows')}"), evidence

    def wv(num, den):
        return WeekValue(num=num, den=den, value=None)

    matched = wv(*rows.get(week, (0.0, 0.0)))
    matched_base = wv(
        median([rows.get(w, (0.0, 0.0))[0] for w in base_weeks]),
        median([rows.get(w, (0.0, 0.0))[1] or 0.0 for w in base_weeks]),
    )
    totals = {w: (num or 0.0, den) for w, num, den in ctx.con.execute(total_sql).fetchall()}
    total_now = wv(*totals.get(week, (0.0, 0.0)))
    restored = restored_total(m, total_now, matched, matched_base)
    if restored is None:
        return _cannot(inv, "the restored denominator is 0"), evidence
    if m.change_as == "relative" and b.baseline == 0:
        return _cannot(inv, "the total's baseline is 0"), evidence

    restored_change = change(restored, b.baseline, m.change_as)
    rest_change = _rest_change(m, week, base_weeks, totals, rows)
    rest_normal = rest_change is not None and b.low <= rest_change <= b.high
    if b.low <= restored_change <= b.high and rest_normal:
        # the total comes back, and the rest of it was normal all along: these segments
        # are the move. A big segment of a broad move restores the total too, but then
        # the rest moved as well (D-046, amended after the strike smoke run).
        verdict = "explains"
    elif b.change is not None and abs(restored_change) <= PART * abs(b.change):
        verdict = "explains_part"
    else:
        verdict = "does_not_explain"
    total_base = median([totals.get(w, (0.0, 0.0))[0] for w in base_weeks])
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
            rest_change=rest_change,
        ),
        evidence,
    )
