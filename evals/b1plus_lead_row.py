"""B1+ with the lead bar and no reading (decision D-071).

The agent may use a lower bar, `lead_k`, for the one written lead it follows. This row
gives B1+ the same bar on every segment its keyword rule links from the change log,
harmless entries included. It is reported beside B1+, not as the headline baseline: it
shows how much of the agent's gain is the bar and how much is the reading.
"""

from agent.claims import flag_linked_lead
from agent.context import RunContext
from agent.record import Alert, Investigation
from agent.runner import STAGES
from agent.scan import _sort_key, scan_stage


def run_b1plus_lead(alert: Alert, ctx: RunContext) -> Investigation:
    inv = Investigation(dataset=ctx.config.dataset, alert=alert)
    for stage in STAGES:
        inv = stage(inv, ctx)
        if stage is scan_stage:
            findings = sorted(flag_linked_lead(inv, ctx), key=_sort_key)
            inv = inv.model_copy(
                update={"scan": inv.scan.model_copy(update={"findings": findings})}
            )
    return inv
