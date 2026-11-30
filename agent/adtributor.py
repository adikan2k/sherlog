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


def _rank_dimension(segments: dict[str, tuple[float, float]]):
    """(qualifies, total surprise, kept items) for one dimension."""
    forecast_total = sum(f for f, _ in segments.values())
    actual_total = sum(a for _, a in segments.values())
    shares = explained_shares(segments)
    scored = []
    for name, (f, a) in segments.items():
        p = f / forecast_total if forecast_total else 0.0
        q = a / actual_total if actual_total else 0.0
        scored.append((name, js_surprise(p, q), shares[name]))

    kept, explained = [], 0.0
    # Most surprising first; ties broken by name so the result never depends on dict order.
    for name, surprise, share in sorted(scored, key=lambda s: (-s[1], s[0])):
        if share > T_EEP:
            kept.append((name, surprise, share))
            explained += share
        if explained >= T_EP:
            break
    return explained >= T_EP, sum(s for _, s, _ in kept), kept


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
    ranked_dims.sort(key=lambda d: d[:3])

    items = []
    for _, _, dimension, kept in ranked_dims:
        for name, surprise, share in sorted(kept, key=lambda k: (-k[2], k[0])):
            items.append(
                RankedItem(
                    dimension=dimension, segment=name, explained_share=share, surprise=surprise
                )
            )
    return items
