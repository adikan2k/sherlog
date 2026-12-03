"""The calibrated share-shift test (decision D-057).

A segment's share is its part of the total: of the numerator for a count or sum, of the
denominator (the mix) for a ratio. Its share move is this week's share minus its median
share of the 4 weeks before. A move the whole market makes (growth, a slow week) moves
no share, so what is left is the segment's own change. The move is judged against the
segment's own past share moves (event weeks left out). Only the SHARE_TOP segments whose
share moved most are judged, so a tiny segment that barely moved cannot fire; `share_k`
comes from a backtest on clean data, never from the cases.
"""

from datetime import date, timedelta

from agent.config import MetricConfig
from agent.metrics import WeekValue
from agent.period import WEEKLY, Period
from agent.record import SegmentFinding
from agent.stats import HISTORY_MAX, median

WEEK = timedelta(weeks=1)
SHARE_TOP = 3


def _size(m: MetricConfig, v: WeekValue | None) -> float:
    if v is None:
        return 0.0
    return (v.den or 0.0) if m.kind == "ratio" else v.num


def shares(m: MetricConfig, segments: dict[str, dict[date, WeekValue]], week: date) -> dict:
    """Each segment's share of the dimension's total in one week; empty if the total is 0."""
    sizes = {name: _size(m, series.get(week)) for name, series in segments.items()}
    total = sum(sizes.values())
    return {name: s / total for name, s in sizes.items()} if total else {}


def share_moves(
    m: MetricConfig,
    segments: dict[str, dict[date, WeekValue]],
    week: date,
    data_start: date | None = None,
    period: Period = WEEKLY,
    skip: frozenset[date] = frozenset(),
) -> dict[str, float]:
    """Each segment's share now minus its median share of the 4 weeks before; empty when
    those weeks are not all inside the data or a total is 0."""
    prior = period.comparable(week, skip=skip)
    if prior is None or (data_start is not None and prior[-1] < data_start):
        return {}
    now, before = shares(m, segments, week), [shares(m, segments, w) for w in prior]
    if not now or not all(before):
        return {}
    return {name: s - median([b[name] for b in before]) for name, s in now.items()}


def share_history(
    m: MetricConfig,
    segments: dict[str, dict[date, WeekValue]],
    week: date,
    data_start: date | None = None,
    skip_weeks: frozenset[date] = frozenset(),
    period: Period = WEEKLY,
) -> dict[date, dict[str, float]]:
    """Each past week's share moves (up to 20 weeks back), event weeks left out."""
    out = {}
    for i in range(1, HISTORY_MAX + 1):
        past = week - WEEK * i
        if past not in skip_weeks:
            out[past] = share_moves(m, segments, past, data_start, period, skip_weeks)
    return out


def _top(findings: list[SegmentFinding]) -> list[SegmentFinding]:
    """The SHARE_TOP findings whose share moved most this week, across every dimension."""
    moved = [f for f in findings if f.share_move is not None and f.share_distance is not None]
    return sorted(moved, key=lambda f: -abs(f.share_move))[:SHARE_TOP]


def top_share_distance(findings: list[SegmentFinding]) -> float | None:
    """The largest distance among the judged share moves: what the backtest calibrates."""
    return max((f.share_distance for f in _top(findings)), default=None)


def flag_share_moves(findings: list[SegmentFinding], k: float | None) -> list[SegmentFinding]:
    """Judge the SHARE_TOP biggest share moves (across every dimension): flagged when the
    distance is at least k. k None means the test is off for this metric."""
    top = {id(f) for f in _top(findings)}
    return [
        f.model_copy(
            update={"share_flagged": k is not None and id(f) in top and f.share_distance >= k}
        )
        for f in findings
    ]
