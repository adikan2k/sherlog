"""The daily check (D-082, spec 5.5): after each load, judge every metric's day against its
normal band, the same way an alert's baseline is judged. Free; no model."""

from __future__ import annotations

from datetime import date

from agent.baseline import baseline_stage
from agent.context import RunContext
from agent.record import Alert, BaselineResult, Investigation


def daily_check(ctx: RunContext, day: date) -> dict[str, BaselineResult]:
    """Each metric's verdict for the day: `moved` is an alert."""
    out = {}
    for name in ctx.config.metrics:
        inv = Investigation(dataset=ctx.config.dataset, alert=Alert(metric=name, week_start=day))
        out[name] = baseline_stage(inv, ctx).baseline
    return out
