"""The agent's tools that look inside a week, at daily grain (D-080, plan task 4)."""

import dataclasses
from datetime import date, timedelta

import pytest

from agent import tools
from agent.record import Alert, Investigation
from agent.stats import median
from agent.tools import call_tool
from tests.test_daily_normal import count, skipping
from tests.toy import WED, WEEK25


def inv_on(day=WED, metric="sales"):
    return Investigation(dataset="toy_daily", alert=Alert(metric=metric, week_start=day))


def drop(day):
    return (
        "DELETE FROM sales WHERE region = 'north' AND sale_id % 10 < 7 "
        f"AND CAST(sold_at AS DATE) = DATE '{day}'"
    )


NORTH = {"dimension": "region", "segment": "north"}


def test_daily_timing_reads_the_alert_day_and_six_before(broken_daily):
    ctx = broken_daily(drop(WED))
    inv, record, summary = call_tool(inv_on(), ctx, "timing", NORTH, 1)
    assert list(summary["days"]) == [
        (WED - timedelta(days=i)).isoformat() for i in range(6, -1, -1)
    ]
    assert summary["first_low_day"] == WED.isoformat()
    usual = median([count(ctx, WED - timedelta(weeks=i), "region = 'north'") for i in (1, 2, 3, 4)])
    assert summary["days"][WED.isoformat()] == {
        "value": count(ctx, WED, "region = 'north'"),
        "usual": usual,
    }
    for day, v in list(summary["days"].items())[:-1]:
        assert v["value"] == pytest.approx(v["usual"], rel=0.15), day
    evidence = inv.evidence[record.evidence_id]
    assert evidence.rows == tools.capture(ctx.con, evidence.queries)


def test_daily_timing_finds_an_earlier_low_day(broken_daily):
    monday = WED - timedelta(days=2)
    ctx = broken_daily(";
".join(drop(monday + timedelta(days=i)) for i in range(3)))
    _, _, summary = call_tool(inv_on(), ctx, "timing", NORTH, 1)
    assert summary["first_low_day"] == monday.isoformat()


def test_daily_timing_ignores_a_low_day_before_a_normal_one(broken_daily):
    """D-082: only the unbroken run of moved days ending on the alert day counts (it was the
    first low day anywhere in the seven, D-080's deferred minor)."""
    ctx = broken_daily(drop(WED - timedelta(days=2)))
    _, _, summary = call_tool(inv_on(), ctx, "timing", NORTH, 1)
    assert summary["first_low_day"] is None


def test_daily_timing_leaves_event_days_out_of_usual(toy_daily_ctx):
    ctx = skipping(toy_daily_ctx, WED - timedelta(weeks=2))
    _, _, summary = call_tool(inv_on(), ctx, "timing", {}, 1)
    days = [WED - timedelta(weeks=i) for i in (1, 3, 4, 5)]
    assert summary["days"][WED.isoformat()]["usual"] == median([count(ctx, d) for d in days])


def test_daily_timing_with_too_little_history_has_no_usual(toy_daily_ctx):
    ctx = skipping(toy_daily_ctx, *(WED - timedelta(weeks=i) for i in range(1, 21)))
    _, _, summary = call_tool(inv_on(), ctx, "timing", {}, 1)
    assert summary["days"][WED.isoformat()]["usual"] is None


def test_compare_weeks_daily_reads_dates_on_the_alerts_weekday(toy_daily_ctx):
    dates = [WED - timedelta(weeks=3), WED]
    args = {**NORTH, "weeks": [d.isoformat() for d in dates]}
    _, record, summary = call_tool(inv_on(), toy_daily_ctx, "compare_weeks", args, 1)
    assert record.error is None
    assert summary["values"] == {
        d.isoformat(): count(toy_daily_ctx, d, "region = 'north'") for d in dates
    }


def test_compare_weeks_daily_refuses_another_weekday(toy_daily_ctx):
    args = {**NORTH, "weeks": [WEEK25.isoformat(), WED.isoformat()]}
    _, record, summary = call_tool(inv_on(), toy_daily_ctx, "compare_weeks", args, 1)
    assert summary is None
    assert record.error == "2024-06-24 is not a Wednesday, the alert's weekday"


def test_a_key_error_in_a_tool_is_a_tool_error(toy_ctx, monkeypatch):
    def broken_tool(inv, ctx, args):
        raise KeyError("x")

    tool = dataclasses.replace(tools.TOOLS["timing"], run=broken_tool)
    monkeypatch.setitem(tools.TOOLS, "timing", tool)
    inv = Investigation(dataset="toy", alert=Alert(metric="sales", week_start=date(2024, 6, 24)))
    _, record, summary = call_tool(inv, toy_ctx, "timing", {}, 1)
    assert summary is None and record.error == "the tool could not read x"
