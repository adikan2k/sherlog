"""Stage: B1+'s structured answer (decision D-032).

Every row ends with an Answer, and the scorer reads only that. B1+'s answer comes
from its rules: the cause type and object from classify, the owners from route, and
the segments in this order: those the scan flagged (most distant first), then the
attribution ranking, without repeats, at most three. B1+ has no way to name a cause,
so its cause id is "unknown" for a business change and "none" for no change.
"""

from agent.context import RunContext
from agent.record import Answer, Investigation, Pair

MAX_PAIRS = 3


def answer_stage(inv: Investigation, ctx: RunContext) -> Investigation:
    cause = inv.classification.cause_type if inv.classification else None
    pairs: list[Pair] = []
    if cause == "internal_business_change":
        candidates = [
            Pair(dimension=f.dimension, segment=f.segment)
            for f in (inv.scan.findings if inv.scan else [])
            if f.any_flag  # its band or a calibrated test (D-057)
        ]
        candidates += [
            Pair(dimension=i.dimension, segment=i.segment)
            for i in (inv.attribution.ranked if inv.attribution else [])
        ]
        for pair in candidates:
            if pair not in pairs:
                pairs.append(pair)
        pairs = pairs[:MAX_PAIRS]

    cause_id = {"internal_business_change": "unknown", "no_real_change": "none"}.get(cause)
    answer = Answer(
        cause_type=cause,
        object=inv.classification.object if inv.classification else None,
        pairs=pairs,
        cause_id=cause_id,
        mechanism=inv.attribution.mechanism
        if inv.attribution and cause == "internal_business_change"
        else None,
        owners=inv.routing.owners if inv.routing else [],
        confidence=None,  # B1+ is rule-based; it states no confidence
        text=None,
    )
    return inv.model_copy(update={"answer": answer})
