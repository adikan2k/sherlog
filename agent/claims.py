"""The claim test (decision D-064): a segment a written business entry names is judged
against a lower bar, `claim_k`, set on clean weeks, because it was picked from a few
written leads rather than from every segment.

B1+ links an entry to segments by its keyword rule (agent/links.py). The agent links one
through a hypothesis's `source`: code checks the id is a business entry in this
investigation's window, and leaves the reading to the model; a misreading shows up as a
false alarm in the eval.
"""

from datetime import date, timedelta

from agent.changes import BUSINESS
from agent.context import RunContext
from agent.links import linked_pairs
from agent.period import WEEKLY, Period
from agent.record import Hypothesis, Investigation, Pair, SegmentFinding
from agent.restore import closes_half

PAIRS_PER_ENTRY = 2  # the most segments one written entry names in the cases (review I1)


def claim_stat(f: SegmentFinding) -> float | None:
    """The segment's strongest evidence of having moved, in robust spreads."""
    values = [v for v in (f.distance, f.contrib_distance, f.share_distance) if v is not None]
    return max(values) if values else None


def lead_stat(f: SegmentFinding) -> float | None:
    """The lead test's statistic (D-071's one fix): the segment's own move and its
    contribution to the total, not its share move, which can jump because other segments
    moved (dev-106)."""
    values = [v for v in (f.distance, f.contrib_distance) if v is not None]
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


def _lead(inv: Investigation) -> Hypothesis | None:
    """The agent's one written lead (D-071): the first of the model's hypotheses that is a
    live internal business change resting on a business entry in this window."""
    business = {c.id for c in inv.changes if c.kind == BUSINESS}
    for h in inv.hypotheses:
        if (
            h.id.startswith("h")
            and h.cause_type == "internal_business_change"
            and h.source in business
            and h.label != "ruled_out"
        ):
            return h
    return None


def lead_timing_ok(
    inv: Investigation, entry_date: date, dimension: str, segment: str, period: Period = WEEKLY
) -> bool:
    """The lead's timing, checked by code against the entry's own date, not the model's
    (D-070's window for an announced change; final review I1): the entry is not dated
    after the alert week, and the segment's first low day, if it has one, is at most
    TIMING_DAYS before the entry. With no timing result for the segment, no lower bar."""
    from agent.verdicts import TIMING_DAYS  # verdicts imports this module

    if entry_date > period.end(inv.alert.week_start):
        return False
    earliest = entry_date - timedelta(days=TIMING_DAYS)
    for c in inv.tool_calls:
        pair = (c.args.get("dimension"), c.args.get("segment"))
        if c.tool == "timing" and c.evidence_id in inv.evidence and pair == (dimension, segment):
            result = inv.evidence[c.evidence_id].result
            low = result.get("first_low_day") or result.get("first_high_day")  # D-082
            return low is None or date.fromisoformat(low) >= earliest
    return False


def flag_lead(inv: Investigation, ctx: RunContext) -> Investigation:
    """Claim-flag the lead's segments that pass the lead test (D-071): lead_stat at least
    lead_k, putting the segment back closes at least half of the total's move, and its
    timing fits the entry's date. A segment some test already flags is left alone: the
    lower bar adds nothing there. Unchanged when the test is off or there is no lead."""
    from agent.scan import _sort_key  # scan imports this module

    k = ctx.config.metrics[inv.alert.metric].lead_k
    lead = _lead(inv)
    if k is None or lead is None or inv.scan is None or inv.baseline is None:
        return inv
    entry = next(c for c in inv.changes if c.id == lead.source)  # _lead checked it is there
    gap = inv.baseline.change
    wanted = {(p.dimension, p.segment) for p in lead.pairs[:PAIRS_PER_ENTRY]}
    changed, findings = False, []
    for f in inv.scan.findings:
        stat = lead_stat(f)
        if (
            (f.dimension, f.segment) in wanted
            and not f.any_flag
            and lead_timing_ok(inv, entry.date, f.dimension, f.segment, ctx.period)
            and stat is not None
            and stat >= k
            and closes_half(f.restored_change, gap)
        ):
            f = f.model_copy(update={"claim_flagged": True, "claim_source": lead.source})
            changed = True
        findings.append(f)
    if not changed:
        return inv
    findings = sorted(findings, key=_sort_key)
    return inv.model_copy(update={"scan": inv.scan.model_copy(update={"findings": findings})})


def flag_linked_lead(inv: Investigation, ctx: RunContext) -> list[SegmentFinding]:
    """The `b1plus_lead` eval row (D-071): B1+ with the lead bar on every segment its
    keyword rule links, with no reading, no one-lead limit and no timing check."""
    findings = inv.scan.findings
    k = ctx.config.metrics[inv.alert.metric].lead_k
    if k is None or inv.baseline is None:
        return findings
    source: dict[tuple[str, str], str] = {}
    for c in inv.changes:
        if c.kind == BUSINESS:
            for pair in linked_pairs(c.summary, findings, ctx.config):
                source.setdefault((pair.dimension, pair.segment), c.id)
    out = []
    for f in findings:
        entry_id = source.get((f.dimension, f.segment))
        stat = lead_stat(f)
        if (
            entry_id
            and not f.claim_flagged
            and stat is not None
            and stat >= k
            and closes_half(f.restored_change, inv.baseline.change)
        ):
            f = f.model_copy(update={"claim_flagged": True, "claim_source": entry_id})
        out.append(f)
    return out
