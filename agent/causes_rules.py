"""Rules about causes that B1+, the agent and the cascade share (decision D-048).

- Precedence: when hypotheses of different cause types are all supported, B1+'s rule
  order decides which one is the answer.
- Internal or external: a business change is an external event only when its week holds
  a calendar event and no single claimed segment explains the move on its own.
"""

from agent.calendar import event_days, event_weeks
from agent.context import RunContext
from agent.record import Hypothesis, Investigation, Pair
from agent.restore import restore

PRECEDENCE = [
    "pipeline_data_bug",
    "dashboard_logic_bug",
    "definition_change",
    "internal_business_change",
    "external_event",
    "no_real_change",
]
BUSINESS = ("internal_business_change", "external_event")


def _rank(cause_type: str) -> int:
    # an internal change and an external event share a rank: they differ only by the calendar
    if cause_type in BUSINESS:
        return PRECEDENCE.index("internal_business_change")
    return PRECEDENCE.index(cause_type)


def winning_causes(supported: list[Hypothesis]) -> list[Hypothesis]:
    """The supported hypotheses of the highest-ranked cause type present."""
    if not supported:
        return []
    best = min(_rank(h.cause_type) for h in supported)
    return [h for h in supported if _rank(h.cause_type) == best]


def in_event_week(inv: Investigation, ctx: RunContext) -> bool:
    start = inv.alert.week_start
    if ctx.period.grain == "day":
        return start in event_days(ctx.events, buffer_days=0)
    return start in event_weeks(ctx.events, buffer_weeks=0)


def external_or_internal(inv: Investigation, ctx: RunContext, pairs: list[Pair]) -> str:
    """ "external_event" when the alert week holds a calendar event and no single pair,
    put back alone, explains the move; otherwise "internal_business_change"."""
    if not in_event_week(inv, ctx):
        return "internal_business_change"
    for pair in pairs:
        result, _ = restore(ctx, inv, [pair])
        if result.verdict == "explains":
            return "internal_business_change"
    return "external_event"
