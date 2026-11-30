"""Code checks every "supported" verdict against the evidence it cites (DESIGN-WEEK2 6.4,
decision D-035). A label the evidence does not back becomes "unclear", with the reason."""

from datetime import timedelta

from agent.config import versions_in
from agent.context import RunContext
from agent.record import Hypothesis, Investigation, Pair
from agent.stats import BASELINE_WEEKS

MIN_EXPLAINED = 0.30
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
    new = versions_in(m, week - timedelta(weeks=BASELINE_WEEKS), week + timedelta(days=6))
    if _cited(h, inv, "definition_versions") and new:
        return None
    return "no cited definition version takes effect in the window"


def _no_change_ok(inv: Investigation) -> str | None:
    if inv.baseline is not None and inv.baseline.status == "moved":
        return "the total moved outside its band"
    if any(f.flagged for f in (inv.scan.findings if inv.scan else [])):
        return "a segment is outside its own band"
    if any(not c.passed for c in inv.checks):
        return "a data check failed"
    if inv.reconcile is not None and inv.reconcile.mismatch:
        return "the dashboard disagrees with the definition"
    return None


def apply_rules(h: Hypothesis, inv: Investigation, ctx: RunContext) -> Hypothesis:
    if h.label != "supported":
        return h
    if h.cause_type in BUSINESS:
        problem = _business_ok(h, inv)
    elif h.cause_type == "pipeline_data_bug":
        problem = _data_bug_ok(h, inv)
    elif h.cause_type == "dashboard_logic_bug":
        problem = _dashboard_ok(h, inv)
    elif h.cause_type == "definition_change":
        problem = _definition_ok(h, inv, ctx)
    else:
        problem = _no_change_ok(inv)
    if problem is None:
        return h
    return h.model_copy(update={"label": "unclear", "rule_note": problem})
