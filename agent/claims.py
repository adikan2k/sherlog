"""The claim test (decision D-064): a segment a written business entry names is judged
against a lower bar, `claim_k`, set on clean weeks, because it was picked from a few
written leads rather than from every segment.

B1+ links an entry to segments by its keyword rule (agent/links.py). The agent links one
through a hypothesis's `source`: code checks the id is a business entry in this
investigation's window, and leaves the reading to the model; a misreading shows up as a
false alarm in the eval.
"""

from agent.changes import BUSINESS
from agent.context import RunContext
from agent.links import linked_pairs
from agent.record import Investigation, Pair, SegmentFinding

PAIRS_PER_ENTRY = 2  # the most segments one written entry names in the cases (review I1)


def claim_stat(f: SegmentFinding) -> float | None:
    """The segment's strongest evidence of having moved, in robust spreads."""
    values = [v for v in (f.distance, f.contrib_distance, f.share_distance) if v is not None]
    return max(values) if values else None


def _flag(
    findings: list[SegmentFinding], named: list[tuple[Pair, str]], k: float | None
) -> list[SegmentFinding]:
    """Mark each named segment whose claim_stat reaches k (k None: the test is off)."""
    if k is None:
        return findings
    source = {}
    for pair, entry_id in named:
        source.setdefault((pair.dimension, pair.segment), entry_id)
    out = []
    for f in findings:
        entry_id = source.get((f.dimension, f.segment))
        stat = claim_stat(f)
        if entry_id and not f.claim_flagged and stat is not None and stat >= k:
            f = f.model_copy(update={"claim_flagged": True, "claim_source": entry_id})
        out.append(f)
    return out


def flag_linked(inv: Investigation, ctx: RunContext) -> list[SegmentFinding]:
    """B1+'s route: every business entry in the window, linked by the keyword rule."""
    findings = inv.scan.findings
    named = [
        (pair, c.id)
        for c in inv.changes
        if c.kind == BUSINESS
        for pair in linked_pairs(c.summary, findings, ctx.config)
    ]
    return _flag(findings, named, ctx.config.metrics[inv.alert.metric].claim_k)


def flag_sources(inv: Investigation, ctx: RunContext) -> Investigation:
    """The agent's route: each hypothesis whose source is a business entry in the window
    lowers the bar for the segments it names."""
    if inv.scan is None:
        return inv
    from agent.scan import _sort_key  # scan imports this module

    business = {c.id for c in inv.changes if c.kind == BUSINESS}
    per_entry: dict[str, list[Pair]] = {}
    for h in inv.hypotheses:  # live business claims only (review I1)
        if h.source not in business or h.cause_type != "internal_business_change":
            continue
        if getattr(h, "label", "unclear") == "ruled_out":
            continue
        kept = per_entry.setdefault(h.source, [])
        for pair in h.pairs:
            if pair not in kept and len(kept) < PAIRS_PER_ENTRY:
                kept.append(pair)
    named = [(pair, entry_id) for entry_id, pairs in per_entry.items() for pair in pairs]
    k = ctx.config.metrics[inv.alert.metric].claim_k
    findings = _flag(inv.scan.findings, named, k)
    if findings == inv.scan.findings:
        return inv
    findings = sorted(findings, key=_sort_key)  # flagged first again (review M1)
    return inv.model_copy(update={"scan": inv.scan.model_copy(update={"findings": findings})})
