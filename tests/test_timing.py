"""The timing tool at daily grain (D-082): it sees a rise as well as a fall, and the start it
reports is the first day of the unbroken run of moved days that ends on the alert day."""

from datetime import timedelta

import pytest

from agent.record import Alert
from agent.runner import run_b1
from agent.tools import call_tool
from evals.daily_toy import DAY, DailyCase, Expect, _on, open_case
from tests import toy

NORTH = {"dimension": "region", "segment": "north"}


def late_rise(*spans) -> DailyCase:
    """North's late share forced to 100% on each (first, last) span."""
    sql = ";\n".join(
        f"UPDATE sales SET late = true WHERE region = 'north' AND {_on(a, b)}" for a, b in spans
    )
    return DailyCase(
        name="late_rise",
        alert=Alert(metric="late_share", week_start=DAY),
        expect=Expect(cause_type="internal_business_change", owner=["regional-sales"], **NORTH),
        sql=sql,
    )


@pytest.fixture
def timing(toy_db, toy_daily_config, tmp_path):
    def run(case, args=NORTH):
        with open_case(case, toy_db, toy_daily_config, toy.DAY_DIR, tmp_path / "w") as ctx:
            inv = run_b1(case.alert, ctx)
            return inv, call_tool(inv, ctx, "timing", args, 1)[2]

    return run


def days(n):
    return DAY - timedelta(days=n)


def test_a_rise_has_a_first_high_day(timing):
    _, summary = timing(late_rise((days(2), DAY)))
    assert summary["first_high_day"] == days(2).isoformat()
    assert "first_low_day" not in summary


def test_an_earlier_separate_move_is_not_the_start(timing):
    _, summary = timing(late_rise((days(6), days(6)), (days(2), DAY)))
    assert summary["first_high_day"] == days(2).isoformat()


def test_the_alert_day_not_moving_gives_none(timing):
    _, summary = timing(late_rise((days(2), DAY)), args={"dimension": "region", "segment": "south"})
    assert summary["first_high_day"] is None


def test_a_fall_keeps_its_old_key(timing):
    case = DailyCase(
        name="fall",
        alert=Alert(metric="sales", week_start=DAY),
        expect=Expect(cause_type="internal_business_change", owner=["regional-sales"], **NORTH),
        sql="DELETE FROM sales WHERE region = 'north' AND sale_id % 10 < 7 AND "
        + _on(days(1), DAY),
    )
    _, summary = timing(case)
    assert set(summary) == {"days", "first_low_day"}
    assert summary["first_low_day"] == days(1).isoformat()


def test_a_rising_rate_goes_through_every_stage(timing):
    """Spec 5.7: a rising ratio is found, put back and routed like a fall."""
    inv, _ = timing(late_rise((days(2), DAY)))
    assert inv.baseline.status == "moved" and inv.baseline.change > 0
    assert inv.answer.cause_type == "internal_business_change"
    assert inv.answer.pairs[0].model_dump() == NORTH
    assert inv.answer.owners == ["regional-sales"]


def test_a_rise_far_from_the_claimed_start_is_refused_in_its_own_words():
    from datetime import date

    from agent.record import Evidence, Hypothesis, Investigation, Pair, ToolCall
    from agent.verdicts import _timing_ok

    call = ToolCall(step=1, tool="timing", args=NORTH, evidence_id="ev-1", error=None, phase="loop")
    found = Evidence(label="timing", queries=[], result={"first_high_day": "2024-06-12"})
    inv = Investigation(
        dataset="toy_daily",
        alert=Alert(metric="late_share", week_start=DAY),
        tool_calls=[call],
        evidence={"ev-1": found},
    )
    h = Hypothesis(
        id="h1",
        cause_type="internal_business_change",
        object=None,
        pairs=[Pair(**NORTH)],
        cause_id="unknown",
        claim="north got late",
        test_plan=["timing"],
        starts_on=DAY,
        source=None,
        cites=["ev-1"],
    )
    note = _timing_ok(h, inv)
    assert note is not None and "first high day, 2024-06-12" in note and date(2024, 6, 12) < DAY
