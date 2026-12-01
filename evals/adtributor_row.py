"""The head-to-head's classic baseline (decision D-066): Adtributor-style attribution
alone, as the prior work runs it. When the total leaves its normal band, the cause is a
business change in the top-ranked segments, routed to the first one's dimension owner;
otherwise there is no real change. It reads no data check, no definition, no change log
and no document, which is the point of comparing with it.
"""

from agent.context import RunContext
from agent.record import Alert, Answer, Investigation, Pair
from agent.route import load_owners
from agent.runner import run_b1

MAX_PAIRS = 3


def run_adtributor(alert: Alert, ctx: RunContext) -> Investigation:
    inv = run_b1(alert, ctx)  # the same band and ranking B1+ computes; only the answer differs
    moved = inv.baseline is not None and inv.baseline.status == "moved"
    ranked = inv.attribution.ranked if inv.attribution and moved else []
    owners = load_owners(ctx.context_dir).get("dimensions", {})
    first = ranked[0].dimension if ranked else None
    answer = Answer(
        cause_type="internal_business_change" if moved else "no_real_change",
        object=None,
        pairs=[Pair(dimension=i.dimension, segment=i.segment) for i in ranked[:MAX_PAIRS]],
        cause_id="unknown" if moved else "none",
        mechanism=inv.attribution.mechanism if ranked else None,
        owners=[owners[first]] if first in owners else [],
        confidence=None,
        text=None,
    )
    return inv.model_copy(update={"answer": answer})
