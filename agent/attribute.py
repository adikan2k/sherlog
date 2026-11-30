"""Stage 4: where did the number move? (decision D-019)

Runs only when the baseline stage said the number moved. For every dimension
the metric may be cut by, it compares each segment's usual value (the mean of
the four baseline weeks) with its value in the alert week, then ranks the
segments with agent.adtributor.
"""

from datetime import timedelta

from agent.adtributor import rank_additive
from agent.context import RunContext
from agent.metrics import segment_totals
from agent.record import Attribution, Evidence, Investigation
from agent.stats import BASELINE_WEEKS


def attribute_stage(inv: Investigation, ctx: RunContext) -> Investigation:
    if inv.baseline is None or inv.baseline.status != "moved":
        return inv.model_copy(update={"attribution": None})
    metric = ctx.config.metrics[inv.alert.metric]
    if metric.kind == "ratio":
        placeholder = Attribution(
            ranked=[],
            mechanism=None,
            direction_agrees=True,
            note="ratio attribution not built yet",
            evidence=[],
        )
        return inv.model_copy(update={"attribution": placeholder})

    week = inv.alert.week_start
    baseline_start = week - timedelta(weeks=BASELINE_WEEKS)
    week_end = week + timedelta(days=7)

    dims, evidence = {}, []
    for dimension in metric.dimensions:
        before, before_ev = segment_totals(ctx.con, metric, dimension, baseline_start, week)
        now, now_ev = segment_totals(ctx.con, metric, dimension, week, week_end)
        segments = {}
        for name in sorted(set(before) | set(now)):
            forecast = before.get(name, (0.0, None))[0] / BASELINE_WEEKS
            segments[name] = (forecast, now.get(name, (0.0, None))[0])
        dims[dimension] = segments
        evidence.append(
            Evidence(
                label=f"{dimension}: usual (mean of {BASELINE_WEEKS} weeks) against the alert week",
                queries=before_ev.queries + now_ev.queries,
                function="agent.adtributor.rank_additive",
                result={name: list(pair) for name, pair in segments.items()},
            )
        )

    first = next(iter(dims.values()))
    gap = sum(a for _, a in first.values()) - sum(f for f, _ in first.values())
    agrees = (gap > 0) == (inv.baseline.change > 0) or gap == 0
    attribution = Attribution(
        ranked=rank_additive(dims),
        mechanism=None,
        direction_agrees=agrees,
        note=None
        if agrees
        else "the segment totals and the headline change point in different directions",
        evidence=evidence,
    )
    return inv.model_copy(update={"attribution": attribution})
