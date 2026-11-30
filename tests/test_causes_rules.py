"""Precedence, internal or external, and B1+'s calendar and contribution rules (D-048)."""

from dataclasses import replace
from datetime import date

import pytest

from agent.adjudicate import adjudicate
from agent.calendar import Event
from agent.causes_rules import external_or_internal, winning_causes
from agent.record import Alert
from agent.runner import run_b1
from agent.summary import summarize
from tests import toy
from tests.agent_steps import NORTH, hyp

# every region loses 30% of its sales in week 25: a broad move, no single segment
BROAD_30 = (
    "DELETE FROM sales WHERE sale_id % 10 < 3 "
    "AND sold_at >= DATE '2024-06-24' AND sold_at < DATE '2024-07-01'"
)
EVENT = Event(
    id="fair", name="Town fair", start=date(2024, 6, 26), end=date(2024, 6, 26), source="test"
)


def with_event(ctx):
    return replace(ctx, events=[EVENT])


def b1(ctx):
    return run_b1(Alert(metric="sales", week_start=toy.WEEK25), ctx)


def supported(h):
    return h.model_copy(update={"label": "supported"})


def test_data_bug_beats_an_echo_segment():
    business, bug = supported(hyp("h1")), supported(hyp("h2", (), "pipeline_data_bug", "sales"))
    assert winning_causes([business, bug]) == [bug]


def test_two_tables_still_lower_confidence(broken):
    ctx = broken(toy.DROP_NORTH_70)
    inv = b1(ctx).model_copy(
        update={
            "hypotheses": [
                supported(hyp("h1", (), "pipeline_data_bug", "sales")),
                supported(hyp("h2", (), "pipeline_data_bug", "returns")),
                supported(hyp("h3")),
            ]
        }
    )
    a = adjudicate(inv, ctx).adjudication
    assert a.confidence == "low" and "2 causes" in " ".join(a.reasons)


def test_a_data_bug_and_its_echo_are_one_cause(broken):
    ctx = broken(toy.DROP_NORTH_70)
    inv = b1(ctx).model_copy(
        update={
            "hypotheses": [
                supported(hyp("h1", (), "pipeline_data_bug", "sales")),
                supported(hyp("h2")),
            ]
        }
    )
    assert "1 causes" not in " ".join(adjudicate(inv, ctx).adjudication.reasons)
    assert adjudicate(inv, ctx).adjudication.confidence != "low"


def test_broad_move_in_an_event_week_is_external(broken):
    ctx = with_event(broken(BROAD_30))
    inv = b1(ctx)
    assert external_or_internal(inv, ctx, []) == "external_event"
    assert external_or_internal(inv, ctx, [NORTH]) == "external_event"  # north alone is part


def test_segment_move_in_an_event_week_stays_internal(broken):
    ctx = with_event(broken(toy.DROP_NORTH_70))
    assert external_or_internal(b1(ctx), ctx, [NORTH]) == "internal_business_change"


def test_no_event_means_internal(broken):
    ctx = broken(BROAD_30)
    assert external_or_internal(b1(ctx), ctx, []) == "internal_business_change"


def test_b1plus_calendar_rule(broken):
    inv = b1(with_event(broken(BROAD_30)))
    assert (inv.classification.cause_type, inv.classification.rule) == (
        "external_event",
        "calendar_event",
    )
    assert inv.answer.pairs == []  # a broad move names no segment
    assert inv.routing.owners == ["sales-analytics"]  # the metric's owner


def test_b1plus_business_on_a_contribution_flag(toy_ctx, monkeypatch):
    monkeypatch.setattr(toy_ctx.config.metrics["sales"], "contrib_k", 0.0)
    inv = b1(toy_ctx)  # the clean toy week: nothing moved, but every distance >= 0 flags
    assert inv.baseline.status == "no_real_change"
    if any(f.contrib_flagged for f in inv.scan.findings):
        assert inv.classification.cause_type == "internal_business_change"
    else:
        pytest.skip("no toy segment has a contribution distance")


def test_summary_lists_the_calendar_events(broken):
    ctx = with_event(broken(BROAD_30))
    text = summarize(b1(ctx), ctx)
    line = next(line for line in text.splitlines() if "Town fair" in line)
    assert "2024-06-26" in line and text.index(line) < (
        text.find("<data>") if "<data>" in text else len(text)
    )


def test_an_external_event_routes_to_the_metrics_owner(broken):
    from agent.agent_classify import route_agent
    from agent.record import Classification

    ctx = with_event(broken(BROAD_30))
    inv = b1(ctx).model_copy(
        update={
            "classification": Classification(
                cause_type="external_event", object=None, rule="model"
            ),
            "hypotheses": [supported(hyp("h1", cause="external_event"))],
        }
    )
    assert route_agent(inv, ctx).routing.owners == ["sales-analytics"]
