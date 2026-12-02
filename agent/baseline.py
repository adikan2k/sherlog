"""Stage 1: did the number really move? (decision D-013)

For a week w:
  baseline(w) = the median of the metric in the 4 weeks before w
  change(w)   = w against baseline(w), as a fraction or in points
Normal swing is learned from the same change computed for each of up to 20
earlier weeks. If this week's change is outside centre +/- 3 spreads of those,
the number moved.
"""

from datetime import date, timedelta

from agent.context import RunContext
from agent.metrics import weekly_series
from agent.period import WEEKLY, Period
from agent.record import BaselineResult, Evidence, Investigation
from agent.stats import (
    BAND_K,
    HISTORY_MAX,
    HISTORY_MIN,
    change,
    median,
    robust_band,
)

WEEK = timedelta(weeks=1)


def _baseline(
    series: dict[date, float | None],
    w: date,
    data_start: date,
    period: Period,
    skip: frozenset[date],
) -> float | None:
    """Median of the 4 periods w is compared with, or None if any of them is missing or
    before the data."""
    prior = period.comparable(w, skip=skip)
    if prior is None or prior[-1] < data_start:
        return None
    values = [series.get(p) for p in prior]
    if any(v is None for v in values):
        return None
    return median(values)


def _change(series, w, change_as, data_start, period, skip) -> tuple[float | None, float | None]:
    """(baseline, change) for week w; change is None when w is not usable."""
    value = series.get(w)
    base = _baseline(series, w, data_start, period, skip)
    if w < data_start or value is None or base is None:
        return base, None
    if change_as == "relative" and base == 0:
        return base, None
    return base, change(value, base, change_as)


def judge_week(
    series: dict[date, float | None],
    week: date,
    change_as: str,
    data_start: date,
    k: float = BAND_K,
    skip_weeks: frozenset[date] = frozenset(),
    period: Period = WEEKLY,
    skip: frozenset[date] = frozenset(),
) -> BaselineResult:
    """Compare one week with its baseline, and the change with the normal band.

    Past weeks in skip_weeks (calendar events, D-044) are left out of the band's
    history. If that leaves too few, the band uses every week and says so. A day's
    baseline leaves the days in skip out as well (D-080); a week's never does."""
    value = series.get(week)
    base, this_change = _change(series, week, change_as, data_start, period, skip)

    def changes(skip):
        out = []
        for i in range(1, HISTORY_MAX + 1):
            past = week - WEEK * i
            if past in skip:
                continue
            _, past_change = _change(series, past, change_as, data_start, period, skip)
            if past_change is not None:
                out.append(past_change)
        return out

    every = changes(frozenset())
    history, band_note = changes(skip_weeks), None
    if len(history) < HISTORY_MIN <= len(every):
        history, band_note = every, period.t("band_note")

    result = {
        "value": value,
        "baseline": base,
        "change": this_change,
        "change_as": change_as,
        "n_history": len(history),
        "excluded_weeks": len(every) - len(history),
        "band_note": band_note,
        "evidence": [],
    }
    if this_change is None or len(history) < HISTORY_MIN:
        empty = {"centre": None, "spread": None, "low": None, "high": None, "distance": None}
        return BaselineResult(status="too_little_history", **result, **empty)

    band = robust_band(history, k)
    if band.spread == 0:
        # Every past week changed by exactly the same amount: any difference is a move.
        distance = None
        moved = this_change != band.centre
    else:
        distance = abs(this_change - band.centre) / band.spread
        moved = not (band.low <= this_change <= band.high)
    return BaselineResult(
        status="moved" if moved else "no_real_change",
        centre=band.centre,
        spread=band.spread,
        low=band.low,
        high=band.high,
        distance=distance,
        **result,
    )


def baseline_stage(inv: Investigation, ctx: RunContext) -> Investigation:
    """Fill in inv.baseline for the alert's metric and week."""
    metric = ctx.config.metrics[inv.alert.metric]
    week = inv.alert.week_start
    # 20 weeks of history, each needing its own 4 earlier weeks: 24 weeks before the alert.
    first = week - ctx.period.history
    series, series_evidence = weekly_series(ctx.con, metric, first, week, ctx.period)
    values = {w: v.value for w, v in series.items()}

    result = judge_week(
        values,
        week,
        metric.change_as,
        ctx.config.data_start,
        k=ctx.config.band_k or BAND_K,
        skip_weeks=ctx.skip_weeks,
        period=ctx.period,
        skip=ctx.skip_weeks,
    )
    result.evidence = [
        Evidence(
            label=f"{metric.name}: {ctx.period.t('alert')} against its baseline and normal band",
            queries=series_evidence.queries,
            function="agent.stats.robust_band",
            result=series_evidence.result,
        )
    ]
    return inv.model_copy(update={"baseline": result})
