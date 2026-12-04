"""D-087 (F-029, F-028): one choice of lead cause serves the report's segments and its owner.
Among causes put-it-back proves fully explain the move, one resting on a business entry in
the window comes first; then the smallest. Routing names a segment's own team if listed."""

from datetime import date
from types import SimpleNamespace

import yaml

from agent.agent_classify import route_agent
from agent.draft import _pairs
from agent.record import (
    Alert,
    ChangeHit,
    Classification,
    Evidence,
    Hypothesis,
    Investigation,
    Pair,
    ToolCall,
)
from agent.verdicts import ranked_causes

WEEK = date(2018, 5, 21)
OWNERS = {
    "dimensions": {"customer_state": "regional-ops", "seller_state": "marketplace"},
    "metrics": {"orders": "commercial-analytics"},
    "segments": {"seller_state": {"RJ": "rio-desk"}},
}


def _hyp(hid, dimension, segment, verdict, share, source=None):
    h = Hypothesis(
        id=hid,
        cause_type="internal_business_change",
        object=None,
        pairs=[Pair(dimension=dimension, segment=segment)],
        cause_id="unknown",
        claim=f"{segment} changed",
        test_plan=[],
        starts_on=None,
        source=source,
        label="supported",
        cites=[f"ev-{hid}"],
    )
    call = ToolCall(
        step=1,
        tool="put_it_back",
        args={"pairs": [{"dimension": dimension, "segment": segment}]},
        evidence_id=f"ev-{hid}",
        error=None,
    )
    ev = Evidence(label="put back", queries=[], result={"verdict": verdict, "share": share})
    return h, call, ev


def _inv(*hyps, note=True) -> Investigation:
    changes = (
        [
            ChangeHit(
                id="CHG-1",
                date=WEEK,
                kind="business_change",
                object="business:general",
                summary="hey team. shipping fees went up for the paulistano shoppers",
                team="ops-chat",
            )
        ]
        if note
        else []
    )
    return Investigation(
        dataset="toy",
        alert=Alert(metric="orders", week_start=WEEK),
        changes=changes,
        classification=Classification(
            cause_type="internal_business_change", object=None, rule="model", cause_id="unknown"
        ),
        hypotheses=[h for h, _, _ in hyps],
        tool_calls=[c for _, c, _ in hyps],
        evidence={c.evidence_id: e for _, c, e in hyps},
    )


def _ctx(tmp_path):
    (tmp_path / "owners.yaml").write_text(yaml.safe_dump(OWNERS), encoding="utf-8")
    return SimpleNamespace(context_dir=tmp_path)


def _lead(inv, tmp_path):
    """(the report's top segment, the routed owner)"""
    routed = route_agent(inv, _ctx(tmp_path))
    top = _pairs(inv)[0]
    return (top.dimension, top.segment), routed.routing.owners[0]


def test_a_cause_resting_on_a_note_leads_and_the_owner_follows_it(tmp_path):
    seller = _hyp("h1", "seller_state", "SP", "explains", 0.30)  # smaller, listed first
    buyer = _hyp("h2", "customer_state", "SP", "explains", 0.40, source="CHG-1")
    inv = _inv(seller, buyer)
    assert ranked_causes(inv)[0].id == "h2"
    assert _lead(inv, tmp_path) == (("customer_state", "SP"), "regional-ops")


def test_without_a_note_the_smallest_full_explanation_leads_and_the_owner_follows(tmp_path):
    buyer = _hyp("h1", "customer_state", "SP", "explains", 0.40)  # listed first, larger
    seller = _hyp("h2", "seller_state", "SP", "explains", 0.30)
    inv = _inv(buyer, seller)
    assert ranked_causes(inv)[0].id == "h2"  # D-047 unchanged
    assert _lead(inv, tmp_path) == (("seller_state", "SP"), "marketplace")  # F-029: agree


def test_a_note_cannot_lift_a_cause_that_does_not_fully_explain(tmp_path):
    decoy = _hyp("h1", "customer_state", "SP", "explains_part", 0.40, source="CHG-1")
    seller = _hyp("h2", "seller_state", "SP", "explains", 0.30)
    assert _lead(_inv(decoy, seller), tmp_path) == (("seller_state", "SP"), "marketplace")


def test_a_cited_entry_that_is_not_in_the_window_counts_for_nothing(tmp_path):
    seller = _hyp("h1", "seller_state", "SP", "explains", 0.30)
    buyer = _hyp("h2", "customer_state", "SP", "explains", 0.40, source="CHG-1")
    inv = _inv(seller, buyer, note=False)
    assert _lead(inv, tmp_path) == (("seller_state", "SP"), "marketplace")


def test_routing_names_a_segments_own_team_when_one_is_listed(tmp_path):  # F-028
    rio = _hyp("h1", "seller_state", "RJ", "explains", 0.10)
    assert _lead(_inv(rio), tmp_path) == (("seller_state", "RJ"), "rio-desk")
