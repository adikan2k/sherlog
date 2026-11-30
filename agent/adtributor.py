"""Where did it move? Adtributor-style ranking (decision D-019).

Pure functions, no database. For each dimension, each segment has a forecast F_i
(what it usually is) and an actual A_i (what it was in the alert week).

  share before   p_i = F_i / F        share now   q_i = A_i / A
  surprise_i     how far its share moved (a Jensen-Shannon term, 0 if unchanged)
  explained_i    (A_i - F_i) / (A - F), its part of the total change

A segment that only moved in step with the total has no surprise. A segment
that drove the change has a large surprise and a large explained share.
"""

import math
from typing import Literal, NamedTuple

from agent.record import RankedItem

T_EEP = 0.10  # a segment must explain at least 10% of the change to be named
T_EP = 0.67  # a dimension qualifies once its named segments explain 67%


def js_surprise(p: float, q: float) -> float:
    """One segment's Jensen-Shannon term: 0.5 * (p ln(2p/(p+q)) + q ln(2q/(p+q)))."""

    def term(x: float) -> float:
        return x * math.log(2 * x / (p + q)) if x > 0 else 0.0

    return 0.5 * (term(p) + term(q))


def explained_shares(segments: dict[str, tuple[float, float]]) -> dict[str, float]:
    """Each segment's part of the total change, before any threshold. They sum to 1."""
    gap = sum(a for _, a in segments.values()) - sum(f for f, _ in segments.values())
    if gap == 0:
        return {name: 0.0 for name in segments}
    return {name: (a - f) / gap for name, (f, a) in segments.items()}


def _walk(scored: list[tuple[str, float, float]]):
    """The Adtributor walk over one dimension's (segment, surprise, explained share).

    Most surprising first; keep a segment if it explains more than T_EEP of the
    change; stop once the kept segments explain T_EP. Ties are broken by name so
    the result never depends on dict order. Returns (qualifies, surprise, kept).
    """
    kept, explained = [], 0.0
    for name, surprise, share in sorted(scored, key=lambda s: (-s[1], s[0])):
        if share > T_EEP:
            kept.append((name, surprise, share))
            explained += share
        if explained >= T_EP:
            break
    return explained >= T_EP, sum(s for _, s, _ in kept), kept


def _rank_dimension(segments: dict[str, tuple[float, float]]):
    """(qualifies, total surprise, kept items) for one dimension of a count or sum."""
    forecast_total = sum(f for f, _ in segments.values())
    actual_total = sum(a for _, a in segments.values())
    shares = explained_shares(segments)
    scored = []
    for name, (f, a) in segments.items():
        p = f / forecast_total if forecast_total else 0.0
        q = a / actual_total if actual_total else 0.0
        scored.append((name, js_surprise(p, q), shares[name]))
    return _walk(scored)


def _flatten(ranked_dims, mechanisms=None) -> list[RankedItem]:
    """Order dimensions (qualified first, then by surprise) and list their kept segments."""
    ranked_dims.sort(key=lambda d: d[:3])
    items = []
    for _, _, dimension, kept in ranked_dims:
        for name, surprise, share in sorted(kept, key=lambda k: (-k[2], k[0])):
            items.append(
                RankedItem(
                    dimension=dimension,
                    segment=name,
                    explained_share=share,
                    surprise=surprise,
                    mechanism=(mechanisms or {}).get((dimension, name)),
                )
            )
    return items


def rank_additive(dims: dict[str, dict[str, tuple[float, float]]]) -> list[RankedItem]:
    """One flat list of (dimension, segment) items, best explanation first.

    dims maps dimension -> segment -> (forecast, actual). Dimensions that qualify
    come first, then by the total surprise of their kept segments. Within a
    dimension, the segment explaining the most comes first.
    """
    ranked_dims = []
    for dimension, segments in dims.items():
        if sum(a for _, a in segments.values()) == sum(f for f, _ in segments.values()):
            return []  # nothing changed, so there is nothing to explain
        qualifies, surprise, kept = _rank_dimension(segments)
        ranked_dims.append((not qualifies, -surprise, dimension, kept))
    return _flatten(ranked_dims)


# --- ratio metrics: mix against within (plan Task 12) ----------------------------------
#
# A rate R = sum(num) / sum(den) can move for two reasons:
#   within  a segment's own rate changed            (north's late rate went up)
#   mix     the segments' weights changed           (more deliveries now come from north)
# For segment i, with weight w = den_i / sum(den) and rate r = num_i / den_i,
# before (0) and in the alert week (1):
#   within_i = w1_i * (r1_i - r0_i)
#   mix_i    = (w1_i - w0_i) * (r0_i - R0)
# and the two parts of all segments add up exactly to R1 - R0.


class RatioCell(NamedTuple):
    num0: float  # baseline weeks, pooled
    den0: float
    num1: float  # alert week
    den1: float


def ratio_parts(cells: dict[str, RatioCell]) -> dict[str, tuple[float, float]]:
    """(within, mix) for each segment of one dimension. They sum to R1 - R0."""
    n0 = sum(c.num0 for c in cells.values())
    d0 = sum(c.den0 for c in cells.values())
    d1 = sum(c.den1 for c in cells.values())
    r_before = n0 / d0 if d0 else 0.0
    parts = {}
    for name, c in cells.items():
        w0 = c.den0 / d0 if d0 else 0.0
        w1 = c.den1 / d1 if d1 else 0.0
        r0 = c.num0 / c.den0 if c.den0 else r_before  # a new segment starts at the old rate
        r1 = c.num1 / c.den1 if c.den1 else r0  # a vanished segment keeps its old rate
        parts[name] = (w1 * (r1 - r0), (w1 - w0) * (r0 - r_before))
    return parts


def _totals(cells: dict[str, RatioCell]) -> tuple[float, float]:
    n0 = sum(c.num0 for c in cells.values())
    d0 = sum(c.den0 for c in cells.values())
    n1 = sum(c.num1 for c in cells.values())
    d1 = sum(c.den1 for c in cells.values())
    return (n0 / d0 if d0 else 0.0), (n1 / d1 if d1 else 0.0)


def rank_ratio(
    dims: dict[str, dict[str, RatioCell]],
) -> tuple[list[RankedItem], Literal["within", "mix"] | None]:
    """Ranked segments for a ratio metric, and whether its move is mostly mix or within.

    Surprise adds the numerator's and the denominator's share shifts, as the
    Adtributor paper does for derived measures. The mechanism is read from the
    top-ranked dimension: mix if its mix parts outweigh its within parts.
    """
    ranked_dims, mechanisms, dim_mechanism = [], {}, {}
    for dimension, cells in dims.items():
        r0, r1 = _totals(cells)
        if r1 == r0:
            return [], None
        parts = ratio_parts(cells)
        n0 = sum(c.num0 for c in cells.values())
        n1 = sum(c.num1 for c in cells.values())
        d0 = sum(c.den0 for c in cells.values())
        d1 = sum(c.den1 for c in cells.values())
        scored = []
        for name, c in cells.items():
            within, mix = parts[name]
            surprise = js_surprise(c.num0 / n0 if n0 else 0.0, c.num1 / n1 if n1 else 0.0)
            surprise += js_surprise(c.den0 / d0 if d0 else 0.0, c.den1 / d1 if d1 else 0.0)
            scored.append((name, surprise, (within + mix) / (r1 - r0)))
            mechanisms[(dimension, name)] = "mix" if abs(mix) > abs(within) else "within"
        total_within = sum(w for w, _ in parts.values())
        total_mix = sum(m for _, m in parts.values())
        dim_mechanism[dimension] = "mix" if abs(total_mix) > abs(total_within) else "within"
        qualifies, surprise, kept = _walk(scored)
        ranked_dims.append((not qualifies, -surprise, dimension, kept))
    items = _flatten(ranked_dims, mechanisms)
    top = min(ranked_dims, key=lambda d: d[:3])[2]
    return items, dim_mechanism[top]
