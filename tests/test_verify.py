"""The loop proposes and rules out; code verifies and decides (D-041, D-047)."""

from datetime import timedelta

import pytest
from pydantic import ValidationError

from agent.llm import FakeClient
from agent.record import Alert, Pair
from agent.runner import run_b1
from agent.test_loop import NextStep, test_loop
from agent.verdicts import decide, something_happened
from agent.verify import VerifyLimits, verify
from tests import toy
from tests.agent_steps import NORTH, hyp, step

WEB = Pair(dimension="channel", segment="web")
SOUTH = Pair(dimension="region", segment="south")


def b1(ctx, week=toy.WEEK25):
    return run_b1(Alert(metric="sales", week_start=week), ctx)


@pytest.fixture
def dropped(broken):
    ctx = broken(toy.DROP_NORTH_70)
    return ctx, b1(ctx)


def loop(ctx, inv, hypotheses, script):
    inv = inv.model_copy(update={"hypotheses": hypotheses})
    return test_loop(inv, ctx, FakeClient({"test_loop": script}))


def label(inv, id_):
    return next(h for h in inv.hypotheses if h.id == id_)


def test_model_cannot_label_supported():
    with pytest.raises(ValidationError):
        NextStep(
            action="label", tool=None, args_json="{}", hypothesis_ids=["h1"], reason=None, cites=[]
        )


def test_rule_out_several_in_one_step(dropped):
    ctx, inv = dropped
    script = [
        step("call_tool", "segment_history", {"dimension": "region", "segment": "south"}),
        step("rule_out", ids=["h1", "h2"], reason="south and east did not move", cites=["ev-1"]),
        step("finish"),
    ]
    out = loop(
        ctx,
        inv,
        [hyp("h1", (SOUTH,)), hyp("h2", (Pair(dimension="region", segment="east"),))],
        script,
    )
    assert [h.label for h in out.hypotheses] == ["ruled_out", "ruled_out"]
    assert label(out, "h1").rule_note == "south and east did not move"


def test_rule_out_needs_cited_evidence(dropped):
    ctx, inv = dropped
    out = loop(ctx, inv, [hyp("h1")], [step("rule_out", ids=["h1"], reason="no"), step("finish")])
    assert label(out, "h1").label == "unclear"


def test_the_prompt_shows_open_hypotheses(dropped):
    ctx, inv = dropped
    fake = FakeClient({"test_loop": [step("finish")]})
    test_loop(inv.model_copy(update={"hypotheses": [hyp("h1"), hyp("h2", (WEB,))]}), ctx, fake)
    assert "Open hypotheses: 2" in fake.calls[0]["user"]


def test_verify_runs_the_required_tests(dropped):
    ctx, inv = dropped
    out = verify(loop(ctx, inv, [hyp("h1")], [step("finish")]), ctx)
    cites = label(out, "h1").cites
    tools = [c.tool for c in out.tool_calls if c.phase == "verify" and c.evidence_id in cites]
    assert tools == ["put_it_back", "segment_history"]


def test_verify_supports_north_and_not_its_echo_alone(dropped):
    ctx, inv = dropped
    out = verify(loop(ctx, inv, [hyp("h1"), hyp("h2", (SOUTH,))], [step("finish")]), ctx)
    assert label(out, "h1").label == "supported"
    assert label(out, "h2").label == "unclear" and label(out, "h2").rule_note


def test_verify_reuses_a_call_the_model_made(dropped):
    ctx, inv = dropped
    script = [
        step("call_tool", "segment_history", {"dimension": "region", "segment": "north"}),
        step("finish"),
    ]
    out = verify(loop(ctx, inv, [hyp("h1")], script), ctx)
    north = {"dimension": "region", "segment": "north"}
    assert [(c.tool, c.args) for c in out.tool_calls].count(("segment_history", north)) == 1


def test_quiet_total_without_flags_is_not_supported(toy_ctx):
    inv = b1(toy_ctx)
    assert not something_happened(inv, [NORTH])
    out = verify(loop(toy_ctx, inv, [hyp("h1")], [step("finish")]), toy_ctx)
    assert label(out, "h1").label == "unclear" and "happened" in label(out, "h1").rule_note


def test_timing_more_than_two_days_off_fails(broken):
    # north's sales gone from Thursday 2024-06-27; the claim says Monday 2024-06-24
    ctx = broken(
        "DELETE FROM sales WHERE region = 'north' "
        "AND sold_at >= DATE '2024-06-27' AND sold_at < DATE '2024-07-01'"
    )
    inv = b1(ctx)
    wrong = hyp("h1", starts_on=toy.WEEK25)
    right = hyp("h2", starts_on=toy.WEEK25 + timedelta(days=3))
    out = verify(loop(ctx, inv, [wrong, right], [step("finish")]), ctx)
    assert label(out, "h1").label == "unclear" and "start" in label(out, "h1").rule_note
    assert label(out, "h2").label == "supported"


def announced(days_before_week):
    from agent.record import ChangeHit

    return ChangeHit(
        id="CHG-0900",
        date=toy.WEEK25 - timedelta(days=days_before_week),
        kind="business_change",
        object="business:region",
        summary="Ended the free-shipping promotion for north",
        team="regional-sales",
    )


def test_a_cited_entry_may_come_before_the_change_shows(broken):
    # D-070: north gone from Thursday 2024-06-27; the entry was written on Friday 06-21
    ctx = broken(
        "DELETE FROM sales WHERE region = 'north' "
        "AND sold_at >= DATE '2024-06-27' AND sold_at < DATE '2024-07-01'"
    )
    entry = announced(3)
    inv = b1(ctx).model_copy(update={"changes": [entry]})
    sourced = hyp("h1", starts_on=entry.date).model_copy(update={"source": entry.id})
    unsourced = hyp("h2", starts_on=entry.date)
    out = verify(loop(ctx, inv, [sourced, unsourced], [step("finish")]), ctx)
    assert label(out, "h1").label == "supported"
    assert label(out, "h2").label == "unclear" and "start" in label(out, "h2").rule_note


def test_a_cited_entry_dated_after_the_change_still_fails(broken):
    # an effect cannot come before what caused it: low day 06-27, entry claims 06-30
    ctx = broken(
        "DELETE FROM sales WHERE region = 'north' "
        "AND sold_at >= DATE '2024-06-27' AND sold_at < DATE '2024-07-01'"
    )
    entry = announced(-6)
    inv = b1(ctx).model_copy(update={"changes": [entry]})
    late = hyp("h1", starts_on=entry.date).model_copy(update={"source": entry.id})
    out = verify(loop(ctx, inv, [late], [step("finish")]), ctx)
    assert label(out, "h1").label == "unclear" and "start" in label(out, "h1").rule_note


def test_verify_respects_its_limits(dropped):
    ctx, inv = dropped
    out = verify(
        loop(ctx, inv, [hyp("h1"), hyp("h2", (WEB,))], [step("finish")]), ctx, VerifyLimits(total=1)
    )
    assert sum(c.phase == "verify" for c in out.tool_calls) == 1


def test_a_passing_test_outranks_the_models_rule_out(dropped):
    # D-050: the model widens the search; only evidence narrows it
    ctx, inv = dropped
    script = [
        step("call_tool", "segment_history", {"dimension": "region", "segment": "north"}),
        step("rule_out", ids=["h1"], reason="seasonal", cites=["ev-1"]),
        step("finish"),
    ]
    out = verify(loop(ctx, inv, [hyp("h1")], script), ctx)
    assert label(out, "h1").label == "supported"
    assert "ruled" in label(out, "h1").rule_note


def test_a_failing_test_keeps_the_models_rule_out(dropped):
    ctx, inv = dropped
    script = [
        step("call_tool", "segment_history", {"dimension": "region", "segment": "south"}),
        step("rule_out", ids=["h1"], reason="south did not move", cites=["ev-1"]),
        step("finish"),
    ]
    out = verify(loop(ctx, inv, [hyp("h1", (SOUTH,))], script), ctx)
    assert label(out, "h1").label == "ruled_out"


def code_hyps(inv):
    return [h for h in inv.hypotheses if h.id.startswith("c")]


def test_code_tests_flagged_segments_the_model_left_out(dropped):
    # dev-002: the model proposed only a data bug, so nothing tested the flagged segments
    ctx, inv = dropped
    bug = hyp("h1", (), cause="pipeline_data_bug", obj="sales")
    out = verify(loop(ctx, inv, [bug], [step("finish")]), ctx)
    north = [h for h in code_hyps(out) if h.pairs == [NORTH]]
    assert len(north) == 1 and north[0].label == "supported"
    assert north[0].cause_type == "internal_business_change"


def test_code_adds_no_hypothesis_for_a_segment_already_claimed(dropped):
    ctx, inv = dropped
    out = verify(loop(ctx, inv, [hyp("h1")], [step("finish")]), ctx)
    assert not [h for h in code_hyps(out) if NORTH in h.pairs]


def test_code_tests_a_failed_check_the_model_left_out(broken):
    ctx = broken("DELETE FROM sales WHERE CAST(sold_at AS DATE) = DATE '2024-06-26'")
    inv = b1(ctx)
    out = verify(loop(ctx, inv, [hyp("h1")], [step("finish")]), ctx)
    bugs = [h for h in code_hyps(out) if h.cause_type == "pipeline_data_bug"]
    assert [(h.object, h.label) for h in bugs] == [("sales", "supported")]


def test_code_tests_no_change_on_a_quiet_week(toy_ctx):
    inv = b1(toy_ctx)
    out = verify(loop(toy_ctx, inv, [hyp("h1")], [step("finish")]), toy_ctx)
    quiet = [h for h in code_hyps(out) if h.cause_type == "no_real_change"]
    assert [h.label for h in quiet] == ["supported"]


def test_decide_falls_back_when_put_it_back_cannot_run(toy_ctx):
    inv = b1(toy_ctx, week=toy.TOY_START + timedelta(weeks=5))  # too little history
    h = hyp("h1")
    assert decide(h, inv, toy_ctx).label == "unclear"


def test_a_hypothesis_keeps_at_most_three_pairs():
    from tests.agent_steps import proposed

    pairs = [Pair(dimension="region", segment=s) for s in ("north", "south", "east", "west")]
    assert len(proposed(pairs, "four").pairs) == 3
