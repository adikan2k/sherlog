"""Stage 4: where did the number move? (decisions D-019, D-024)

Runs only when the baseline stage said the number moved. For every dimension
the metric may be cut by, it compares each segment in the four baseline weeks
with the same segment in the alert week, then ranks the segments with
agent.adtributor:
  - a count or sum: each segment's usual value is its mean over the four weeks;
  - a ratio: each segment's numerator and denominator are pooled over the four
    weeks, and the change is split into mix and within.
"""

from datetime import timedelta

from agent.adtributor import RatioCell, rank_additive, rank_ratio
from agent.context import RunContext
from agent.metrics import segment_totals
from agent.record import Attribution, Evidence, Investigation
from agent.stats import BASELINE_WEEKS

DISAGREE_NOTE = "the segment totals and the headline change point in different directions"


def _cells(ctx, metric, dimension, week):
    """Each segment's numerator and denominator: four baseline weeks, then the alert week."""
    before, before_ev = segment_totals(
        ctx.con, metric, dimension, week - timedelta(weeks=BASELINE_WEEKS), week
    )
    now, now_ev = segment_totals(ctx.con, metric, dimension, week, week + timedelta(days=7))
    names = sorted(set(before) | set(now))
    zero = (0.0, 0.0)
    pairs = {name: (before.get(name, zero), now.get(name, zero)) for name in names}
    return pairs, before_ev.queries + now_ev.queries


def attribute_stage(inv: Investigation, ctx: RunContext) -> Investigation:
    if inv.baseline is None or inv.baseline.status != "moved":
        return inv.model_copy(update={"attribution": None})
    metric = ctx.config.metrics[inv.alert.metric]
    week = inv.alert.week_start
    is_ratio = metric.kind == "ratio"
    function = "agent.adtributor.rank_ratio" if is_ratio else "agent.adtributor.rank_additive"

    dims, evidence = {}, []
    for dimension in metric.dimensions:
        pairs, queries = _cells(ctx, metric, dimension, week)
        if is_ratio:
            segments = {
                name: RatioCell(b[0], b[1] or 0.0, n[0], n[1] or 0.0)
                for name, (b, n) in pairs.items()
            }
            result = {name: list(cell) for name, cell in segments.items()}
        else:
            segments = {name: (b[0] / BASELINE_WEEKS, n[0]) for name, (b, n) in pairs.items()}
            result = {name: list(pair) for name, pair in segments.items()}
        dims[dimension] = segments
        label = (
            f"{dimension}: four baseline weeks pooled against the alert week"
            if is_ratio
            else f"{dimension}: usual (mean of {BASELINE_WEEKS} weeks) against the alert week"
        )
        evidence.append(Evidence(label=label, queries=queries, function=function, result=result))

    first = next(iter(dims.values()))
    if is_ratio:
        ranked, mechanism = rank_ratio(dims)
        n0 = sum(c.num0 for c in first.values())
        d0 = sum(c.den0 for c in first.values())
        n1 = sum(c.num1 for c in first.values())
        d1 = sum(c.den1 for c in first.values())
        gap = (n1 / d1 if d1 else 0.0) - (n0 / d0 if d0 else 0.0)
    else:
        ranked, mechanism = rank_additive(dims), None
        gap = sum(a for _, a in first.values()) - sum(f for f, _ in first.values())
    agrees = gap == 0 or (gap > 0) == (inv.baseline.change > 0)
    # The shares divide by the gap against the baseline weeks' mean (or pooled rate). If
    # that gap points the other way from the headline change (against their median),
    # the shares would explain a different move, so rank nothing (final review, finding 4).
    attribution = Attribution(
        ranked=ranked if agrees else [],
        mechanism=mechanism,
        direction_agrees=agrees,
        note=None if agrees else DISAGREE_NOTE,
        evidence=evidence,
    )
    return inv.model_copy(update={"attribution": attribution})
