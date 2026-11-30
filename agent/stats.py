"""The arithmetic behind "did the number move?" (decision D-013).

Pure functions only: numbers in, numbers out, no database. That keeps them easy
to test and easy to re-run when the adjudicator checks a reported figure.

The constants are fixed before any case is scored. They may change only after
the backtest on clean data (plan Task 11), never to fit case labels.
"""

from collections.abc import Sequence

from pydantic import BaseModel

BASELINE_WEEKS = 4  # a week is compared with the median of the 4 weeks before it
HISTORY_MAX = 20  # normal swing is learned from at most the 20 weeks before the alert
HISTORY_MIN = 12  # and needs at least 12 of them
BAND_K = 3.0  # the band is centre +/- 3 spreads
MAD_SCALE = 1.4826  # makes the median absolute deviation read like a standard deviation


class Band(BaseModel):
    centre: float
    spread: float
    low: float
    high: float


def median(xs: Sequence[float]) -> float:
    """The middle value; for an even count, the mean of the two middle values."""
    if not xs:
        raise ValueError("median of an empty list")
    ordered = sorted(xs)
    mid = len(ordered) // 2
    if len(ordered) % 2:
        return ordered[mid]
    return (ordered[mid - 1] + ordered[mid]) / 2


def change(value: float, baseline: float, change_as: str) -> float:
    """How far value is from baseline: a fraction (-0.2 is 20% down) or a difference in points."""
    if change_as == "points":
        return value - baseline
    return value / baseline - 1


def robust_band(changes: Sequence[float], k: float = BAND_K) -> Band:
    """The normal range of week-on-baseline changes, built so one odd week cannot stretch it.

    centre = the median change
    spread = MAD_SCALE x the median distance of each change from the centre
    band   = centre - k x spread  to  centre + k x spread
    """
    centre = median(changes)
    spread = MAD_SCALE * median([abs(c - centre) for c in changes])
    return Band(centre=centre, spread=spread, low=centre - k * spread, high=centre + k * spread)
