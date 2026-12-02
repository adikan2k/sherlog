"""The lead test (D-071): the agent's one written lead gets a lower, calibrated bar.

Most tests take the north drop and hide every flag, the way a 2017 week's wide band hides
a real move: the total looks normal and no segment is flagged, so only the lead can show
that something happened.
"""

from datetime import timedelta

from agent.llm import FakeClient
from agent.record import Alert, ChangeHit, Pair
from agent.runner import run_b1
from agent.test_loop import test_loop
from agent.verify import verify
from tests import toy
from tests.agent_steps import NORTH, hyp, step

SOUTH = Pair(dimension="region", segment="south")
LATE_NORTH = (
    "DELETE FROM sales WHERE region = 'north' "
    "AND sold_at >= DATE '2024-06-27' AND sold_at < DATE '2024-07-01'"
)


def entry(days_before_week=3):
    return ChangeHit(
        id="CHG-0900",
        date=toy.WEEK25 - timedelta(days=days_before_week),
        kind="business_change",
        object="business:region",
        summary="Ended the free-shipping promotion for north",
        team="regional-sales",
    )


def quiet_looking(ctx, monkeypatch, change, lead_k=0.5):
    monkeypatch.setattr(ctx.config.metrics["sales"], "lead_k", lead_k)
    inv = run_b1(Alert(metric="sales", week_start=toy.WEEK25), ctx)
    off = {"flagged": False, "contrib_flagged": False, "share_flagged": False}
    hidden = [f.model_copy(update=off | {"claim_flagged": False}) for f in inv.scan.findings]
    return inv.model_copy(
        update={
            "baseline": inv.baseline.model_copy(update={"status": "no_real_change"}),
            "scan": inv.scan.model_copy(update={"findings": hidden}),
            "changes": [change],
        }
    )


def sourced(id_, pairs=(NORTH,), cause="internal_business_change", starts_on=None):
    return hyp(id_, pairs, cause=cause, starts_on=starts_on).model_copy(
        update={"source": "CHG-0900"}
    )


def run(ctx, inv, hypotheses):
    inv = inv.model_copy(update={"hypotheses": hypotheses})
    return verify(test_loop(inv, ctx, FakeClient({"test_loop": [step("finish")]})), ctx)


def label(inv, id_):
    return next(h for h in inv.hypotheses if h.id == id_)


def finding(inv, segment):
    return next(f for f in inv.scan.findings if f.segment == segment)


def test_a_sourced_lead_is_supported_below_the_band(broken, monkeypatch):
    ctx = broken(toy.DROP_NORTH_70)
    out = run(ctx, quiet_looking(ctx, monkeypatch, entry()), [sourced("h1")])
    assert label(out, "h1").label == "supported"
    north = finding(out, "north")
    assert north.claim_flagged and north.claim_source == "CHG-0900"


def test_without_lead_k_nothing_changes(broken, monkeypatch):
    ctx = broken(toy.DROP_NORTH_70)
    out = run(ctx, quiet_looking(ctx, monkeypatch, entry(), lead_k=None), [sourced("h1")])
    assert label(out, "h1").label == "unclear" and "happened" in label(out, "h1").rule_note


def test_an_unsourced_hypothesis_gets_no_lead(broken, monkeypatch):
    ctx = broken(toy.DROP_NORTH_70)
    out = run(ctx, quiet_looking(ctx, monkeypatch, entry()), [hyp("h1")])
    assert label(out, "h1").label == "unclear"
    assert not finding(out, "north").claim_flagged


def test_only_the_first_lead_counts(broken, monkeypatch):
    ctx = broken(toy.DROP_NORTH_70)
    inv = quiet_looking(ctx, monkeypatch, entry())
    out = run(ctx, inv, [sourced("h1", (SOUTH,)), sourced("h2")])
    assert not finding(out, "north").claim_flagged
    assert label(out, "h2").label == "unclear"


def test_a_lead_that_does_not_close_the_gap_fails(broken, monkeypatch):
    ctx = broken(toy.DROP_NORTH_70)
    out = run(ctx, quiet_looking(ctx, monkeypatch, entry()), [sourced("h1", (SOUTH,))])
    assert label(out, "h1").label == "unclear"
    assert not finding(out, "south").claim_flagged


def test_a_lead_that_starts_after_the_change_fails(broken, monkeypatch):
    # Review Focus 1: north gone from Thursday 06-27; the entry claims Sunday 06-30
    ctx = broken(LATE_NORTH)
    late = entry(days_before_week=-6)
    out = run(ctx, quiet_looking(ctx, monkeypatch, late), [sourced("h1", starts_on=late.date)])
    assert label(out, "h1").label == "unclear"
    assert not finding(out, "north").claim_flagged


def test_an_external_event_is_never_the_lead(broken, monkeypatch):
    # Review Focus 4
    ctx = broken(toy.DROP_NORTH_70)
    out = run(
        ctx, quiet_looking(ctx, monkeypatch, entry()), [sourced("h1", cause="external_event")]
    )
    assert not finding(out, "north").claim_flagged


def test_no_change_is_not_supported_when_the_lead_passes(broken, monkeypatch):
    # deferred minor M3: a passing lead blocks code's "no real change"
    ctx = broken(toy.DROP_NORTH_70)
    out = run(ctx, quiet_looking(ctx, monkeypatch, entry()), [sourced("h1")])
    quiet = [h for h in out.hypotheses if h.cause_type == "no_real_change"]
    assert quiet and all(h.label != "supported" for h in quiet)


def test_lead_stat_ignores_the_share_move():
    # D-071's one fix (dev-106): a share can jump because other segments moved
    from agent.claims import lead_stat
    from tests.test_share import finding as share_finding

    f = share_finding("a", 0.1, 2.0).model_copy(
        update={"distance": 1.5, "contrib_distance": 1.4, "share_distance": 2.7}
    )
    assert lead_stat(f) == 1.5


def test_a_lead_carried_only_by_its_share_move_fails(broken, monkeypatch):
    ctx = broken(toy.DROP_NORTH_70)
    inv = quiet_looking(ctx, monkeypatch, entry(), lead_k=2.0)
    weak = {"distance": 1.5, "contrib_distance": 1.4, "share_distance": 9.0}
    findings = [f.model_copy(update=weak) if f.segment == "north" else f for f in inv.scan.findings]
    inv = inv.model_copy(update={"scan": inv.scan.model_copy(update={"findings": findings})})
    out = run(ctx, inv, [sourced("h1")])
    assert not finding(out, "north").claim_flagged and label(out, "h1").label == "unclear"


# The final review's fixes (Important 1 and 2): code times the lead against the entry's own
# date, and the lead neither touches an already-flagged segment nor rewrites model notes.


def test_a_lead_with_no_claimed_start_is_still_timed(broken, monkeypatch):
    # north gone from Thursday 06-27; the entry is dated Sunday 06-30; the model gave no date
    ctx = broken(LATE_NORTH)
    out = run(ctx, quiet_looking(ctx, monkeypatch, entry(days_before_week=-6)), [sourced("h1")])
    assert not finding(out, "north").claim_flagged
    assert label(out, "h1").label == "unclear"


def test_the_lead_is_timed_against_the_entry_not_the_models_date(broken, monkeypatch):
    # the model's date matches the first low day, but the entry is dated three days later
    ctx = broken(LATE_NORTH)
    inv = quiet_looking(ctx, monkeypatch, entry(days_before_week=-6))
    out = run(ctx, inv, [sourced("h1", starts_on=toy.WEEK25 + timedelta(days=3))])
    assert not finding(out, "north").claim_flagged


def test_an_entry_dated_after_the_alert_week_gets_no_lead(broken, monkeypatch):
    ctx = broken(toy.DROP_NORTH_70)
    out = run(ctx, quiet_looking(ctx, monkeypatch, entry(days_before_week=-8)), [sourced("h1")])
    assert not finding(out, "north").claim_flagged


def test_the_lead_cites_the_timing_call_code_ran(broken, monkeypatch):
    ctx = broken(toy.DROP_NORTH_70)
    out = run(ctx, quiet_looking(ctx, monkeypatch, entry()), [sourced("h1")])
    timing = [
        c
        for c in out.tool_calls
        if c.tool == "timing" and c.args.get("segment") == "north" and c.phase == "verify"
    ]
    assert timing and timing[0].evidence_id in label(out, "h1").cites


def test_an_already_flagged_segment_is_left_alone(broken, monkeypatch):
    # the total moved and north is flagged by its band: the lower bar adds nothing
    ctx = broken(toy.DROP_NORTH_70)
    monkeypatch.setattr(ctx.config.metrics["sales"], "lead_k", 0.5)
    inv = run_b1(Alert(metric="sales", week_start=toy.WEEK25), ctx)
    inv = inv.model_copy(update={"changes": [entry()]})
    assert finding(inv, "north").any_flag
    out = run(ctx, inv, [sourced("h1")])
    assert not finding(out, "north").claim_flagged


def test_deciding_again_keeps_the_models_rule_out_note(broken, monkeypatch):
    # D-050's note must survive when the lead changes the scan and every label is redone
    import agent.verify

    def reorder(inv, ctx):
        findings = list(reversed(inv.scan.findings))
        return inv.model_copy(update={"scan": inv.scan.model_copy(update={"findings": findings})})

    monkeypatch.setattr(agent.verify, "flag_lead", reorder)
    ctx = broken(toy.DROP_NORTH_70)
    inv = run_b1(Alert(metric="sales", week_start=toy.WEEK25), ctx)
    no = hyp("h2").model_copy(update={"label": "ruled_out", "rule_note": "model said no"})
    out = run(ctx, inv, [no])
    assert label(out, "h2").label == "supported"
    assert "model ruled this out" in (label(out, "h2").rule_note or "")
