"""Code decides every hypothesis the model left open (decisions D-035, D-041, D-047).

The model proposes and may rule out; it never labels anything supported. After the
verify step has run each hypothesis's required tests, `decide` reads the cited evidence
and labels the hypothesis supported, or unclear with the reason. A passing test outranks
the model's rule-out; a failing one leaves the rule-out standing (D-050).
"""

from datetime import date, timedelta

from agent.config import versions_in
from agent.context import RunContext
from agent.period import WEEKLY, Period
from agent.record import Hypothesis, Investigation, Pair
from agent.stats import BASELINE_WEEKS

MIN_EXPLAINED = 0.30
TIMING_DAYS = 2  # a claimed start may be off by at most 2 days (DESIGN-WEEK3 3.3)
BUSINESS = ("internal_business_change", "external_event")


def _cited(h: Hypothesis, inv: Investigation, tool: str) -> list[tuple[dict, object]]:
    """(args, summary) of each cited evidence that the named tool produced."""
    calls = {c.evidence_id: c for c in inv.tool_calls if c.evidence_id}
    out = []
    for ev_id in h.cites:
        call, ev = calls.get(ev_id), inv.evidence.get(ev_id)
        if call is not None and ev is not None and call.tool == tool:
            out.append((call.args, ev.result))
    return out


def _business_ok(h: Hypothesis, inv: Investigation) -> str | None:
    def same(p: Pair, dimension, segment) -> bool:
        return (p.dimension, p.segment) == (dimension, segment)

    for p in h.pairs:
        for args, result in _cited(h, inv, "segment_history"):
            if same(p, args.get("dimension"), args.get("segment")) and result["status"] == "moved":
                return None
        for f in inv.scan.findings if inv.scan else []:
            if f.flagged and same(p, f.dimension, f.segment):
                return None
        for r in inv.attribution.ranked if inv.attribution else []:
            if same(p, r.dimension, r.segment) and r.explained_share >= MIN_EXPLAINED:
                return None
    return (
        "no segment of this claim is outside its own band (cited segment_history or the "
        f"scan), and none explains {MIN_EXPLAINED:.0%} of the change"
    )


def _data_bug_ok(h: Hypothesis, inv: Investigation) -> str | None:
    for args, result in _cited(h, inv, "data_checks"):
        if h.object in (None, args.get("table")) and any(not c["passed"] for c in result["checks"]):
            return None
    return "no cited data check failed"


def _dashboard_ok(h: Hypothesis, inv: Investigation) -> str | None:
    if any(result["mismatch"] for _, result in _cited(h, inv, "reconcile")):
        return None
    return "no cited reconcile shows a mismatch"


def _definition_ok(h: Hypothesis, inv: Investigation, ctx: RunContext) -> str | None:
    m = ctx.config.metrics[inv.alert.metric]
    week = inv.alert.week_start
    new = versions_in(m, week - timedelta(weeks=BASELINE_WEEKS), ctx.period.end(week))
    if _cited(h, inv, "definition_versions") and new:
        return None
    return "no cited definition version takes effect in the window"


def _no_change_ok(inv: Investigation) -> str | None:
    if inv.baseline is not None and inv.baseline.status == "moved":
        return "the total moved outside its band"
    if any(f.any_flag for f in (inv.scan.findings if inv.scan else [])):
        return "a segment is outside its band or flagged by a calibrated test"
    if any(not c.passed for c in inv.checks):
        return "a data check failed"
    if inv.reconcile is not None and inv.reconcile.mismatch:
        return "the dashboard disagrees with the definition"
    return None


def something_happened(inv: Investigation, pairs: list[Pair]) -> bool:
    """Was there a move to explain? The total outside its band, or one of the pairs flagged
    by the scan's band or by a calibrated test (contribution, share shift) (DESIGN-WEEK3 3.2)."""
    if inv.baseline is not None and inv.baseline.status == "moved":
        return True
    wanted = {(p.dimension, p.segment) for p in pairs}
    return any(
        (f.dimension, f.segment) in wanted and f.any_flag
        for f in (inv.scan.findings if inv.scan else [])
    )


def restore_result(h: Hypothesis, inv: Investigation) -> dict | None:
    """The put-it-back result for exactly this hypothesis's pairs, if it was run."""
    wanted = {(p.dimension, p.segment) for p in h.pairs}
    for args, result in _cited(h, inv, "put_it_back"):
        if {(p["dimension"], p["segment"]) for p in args.get("pairs", [])} == wanted:
            return result
    return None


def restore_verdict(h: Hypothesis, inv: Investigation) -> str | None:
    result = restore_result(h, inv)
    return result["verdict"] if result else None


def _announced(h: Hypothesis, inv: Investigation) -> bool:
    """Does the claim rest on a business entry in this window? Its date is then an
    announcement, and the change may show later (D-070)."""
    return any(c.id == h.source and c.kind == "business_change" for c in inv.changes)


def ranked_causes(inv: Investigation) -> list[Hypothesis]:
    """The supported business hypotheses, lead first: one choice for the report's segments
    and its owner (D-087, F-029). Among those put-it-back says fully explain the move, one
    resting on a business entry in the window comes first, then the one covering the least
    of the total, since naming a whole dimension "explains" everything trivially (D-047);
    with none fully explaining, the model's order stands."""
    supported = [h for h in inv.hypotheses if h.label == "supported" and h.cause_type in BUSINESS]
    full = [h for h in supported if restore_verdict(h, inv) == "explains"]
    if not full:
        return supported
    pool = [h for h in full if _announced(h, inv)] or full

    def coverage(h):
        share = (restore_result(h, inv) or {}).get("share")
        return share if share is not None else 1.0

    smallest = min(coverage(h) for h in pool)
    return [h for h in pool if coverage(h) == smallest]


def _timing_ok(h: Hypothesis, inv: Investigation, period: Period = WEEKLY) -> str | None:
    if h.starts_on is None or not h.pairs:
        return None
    first = (h.pairs[0].dimension, h.pairs[0].segment)
    week_end = period.end(inv.alert.week_start)
    for args, result in _cited(h, inv, "timing"):
        start = result.get("first_low_day") or result.get("first_high_day")  # D-082: a rise
        if (args.get("dimension"), args.get("segment")) == first and start:
            low = date.fromisoformat(start)
            word = "high" if result.get("first_high_day") else "low"
            lag = (low - h.starts_on).days
            if _announced(h, inv):
                if lag < -TIMING_DAYS or low > week_end:
                    return (
                        f"the first {word} day, {low}, is more than {TIMING_DAYS} days before the "
                        f"announced start {h.starts_on}, {period.t('after_alert')}"
                    )
            elif period.grain == "day":
                # F-027, D-086: a daily alert is often one day of an incident that began
                # earlier, and a start no note announces is only the model's guess. The
                # start is the data's first moved day; it fails only if that is after the
                # alert day.
                if low > inv.alert.week_start:
                    return (
                        f"the first {word} day, {low}, is after the alert day "
                        f"{inv.alert.week_start}"
                    )
            elif abs(lag) > TIMING_DAYS:
                return (
                    f"the claimed start {h.starts_on} is more than {TIMING_DAYS} days from the "
                    f"first {word} day, {low}"
                )
    return None


def _business_decision(h: Hypothesis, inv: Investigation, period: Period = WEEKLY) -> str | None:
    if not something_happened(inv, h.pairs):
        return "nothing happened to explain: the total is inside its band and no pair is flagged"
    verdict = restore_verdict(h, inv)
    if verdict in ("explains", "explains_part"):
        return _timing_ok(h, inv, period)
    if verdict in (None, "cannot_run"):  # D-035's band-or-30% rule decides instead
        return _business_ok(h, inv) or _timing_ok(h, inv, period)
    return "putting these segments back does not bring the total back"


def decide(h: Hypothesis, inv: Investigation, ctx: RunContext) -> Hypothesis:
    """Supported when the cited evidence passes the rule for its cause type, even if the
    model ruled it out (D-050); otherwise the model's rule-out stands, or unclear with the
    reason."""
    if h.cause_type in BUSINESS:
        problem = _business_decision(h, inv, ctx.period)
    elif h.cause_type == "pipeline_data_bug":
        problem = _data_bug_ok(h, inv)
    elif h.cause_type == "dashboard_logic_bug":
        problem = _dashboard_ok(h, inv)
    elif h.cause_type == "definition_change":
        problem = _definition_ok(h, inv, ctx)
    else:
        problem = _no_change_ok(inv)
    if problem is None:
        note = None
        if h.label == "ruled_out":
            note = f"the model ruled this out ({h.rule_note}); its test passed"
        return h.model_copy(update={"label": "supported", "rule_note": note})
    if h.label == "ruled_out":
        return h
    return h.model_copy(update={"label": "unclear", "rule_note": problem})
