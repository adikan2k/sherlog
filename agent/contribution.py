"""The calibrated contribution test (decision D-045).

A segment's contribution in a week is how much it moved the total, as a share of the
total's baseline. This week's contribution is compared with the segment's own past
contributions (event weeks left out); a robust distance of at least the metric's
`contrib_k` flags it. contrib_k is set in the dataset's metrics.yaml from a backtest on
clean data only, never from the cases.
"""

from datetime import date, timedelta

from agent.config import MetricConfig
from agent.metrics import WeekValue
from agent.period import WEEKLY, Period
from agent.stats import HISTORY_MAX, HISTORY_MIN, MAD_SCALE, median

WEEK = timedelta(weeks=1)


def contribution(
    m: MetricConfig,
    seg_now: WeekValue,
    seg_base: WeekValue,
    total_now: WeekValue,
    total_base: WeekValue,
) -> float | None:
    """How much this segment moved the total, as a share of the total's baseline."""
    if m.kind == "ratio":
        if not total_now.den or not total_base.den or not total_base.value:
            return None
        moved = seg_now.num / total_now.den - seg_base.num / total_base.den
        return moved / total_base.value
    if not total_base.num:
        return None
    return (seg_now.num - seg_base.num) / total_base.num


def contribution_distance(history: list[float], this_week: float | None) -> float | None:
    """How unusual this week's contribution is for the segment, in robust spreads."""
    if this_week is None or len(history) < HISTORY_MIN:
        return None
    centre = median(history)
    spread = MAD_SCALE * median([abs(h - centre) for h in history])
    if spread == 0:
        return None
    return abs(this_week - centre) / spread


def _at(series: dict[date, WeekValue], week: date) -> WeekValue:
    return series.get(week) or WeekValue(num=0.0, den=0.0, value=None)


def _median_value(values: list[WeekValue]) -> WeekValue:
    num = median([v.num for v in values])
    den = median([v.den or 0.0 for v in values])
    return WeekValue(num=num, den=den, value=num / den if den else None)


def contributions(
    m: MetricConfig,
    segments: dict[str, dict[date, WeekValue]],
    week: date,
    data_start: date | None = None,
    period: Period = WEEKLY,
    skip: frozenset[date] = frozenset(),
) -> dict[str, float | None]:
    """Every segment's contribution in one week; empty when its 4 baseline weeks are
    not all inside the data."""
    prior = period.comparable(week, skip=skip)
    if prior is None or (data_start is not None and prior[-1] < data_start):
        return {}

    def total(w: date) -> WeekValue:
        num = sum(_at(s, w).num for s in segments.values())
        den = sum(_at(s, w).den or 0.0 for s in segments.values())
        return WeekValue(num=num, den=den, value=num / den if den else None)

    total_now = total(week)
    total_base = _median_value([total(w) for w in prior])
    return {
        name: contribution(
            m,
            _at(series, week),
            _median_value([_at(series, w) for w in prior]),
            total_now,
            total_base,
        )
        for name, series in segments.items()
    }


def contribution_history(
    m: MetricConfig,
    segments: dict[str, dict[date, WeekValue]],
    week: date,
    data_start: date | None = None,
    skip_weeks: frozenset[date] = frozenset(),
    period: Period = WEEKLY,
) -> dict[date, dict[str, float | None]]:
    """Each past week's contributions (up to 20 weeks back), event weeks left out."""
    out = {}
    for i in range(1, HISTORY_MAX + 1):
        past = week - WEEK * i
        if past not in skip_weeks:
            out[past] = contributions(m, segments, past, data_start, period, skip_weeks)
    return out


def judge_contribution(
    m: MetricConfig,
    name: str,
    this_week: dict[str, float | None],
    history: dict[date, dict[str, float | None]],
) -> tuple[float | None, float | None, bool]:
    """(contribution, distance, flagged) for one segment."""
    past = [h[name] for h in history.values() if h.get(name) is not None]
    value = this_week.get(name)
    distance = contribution_distance(past, value)
    k = m.contrib_k
    return value, distance, k is not None and distance is not None and distance >= k
