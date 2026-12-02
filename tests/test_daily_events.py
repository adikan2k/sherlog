"""Known events, data checks and dashboards at daily grain (D-080, plan task 5)."""

import dataclasses
from datetime import date, timedelta

import pytest
import yaml

from agent.baseline import baseline_stage
from agent.calendar import Event, event_days, event_weeks
from agent.causes_rules import in_event_week
from agent.reconcile import reconcile_stage
from agent.record import Alert, Investigation
from agent.tools import call_tool
from agent.validate import validate_stage
from evals.simulate import background_changelog
from tests import toy
from tests.toy import WED, WEEK25


def event(start, end):
    return Event(id="e", name="SIMULATED", start=start, end=end, source="test")


def inv_on(day=WED, dataset="toy_daily"):
    return Investigation(dataset=dataset, alert=Alert(metric="sales", week_start=day))


def with_events(ctx, *events):
    return dataclasses.replace(ctx, events=list(events))


def test_event_days_include_the_buffer_and_nothing_before():
    days = event_days([event(date(2024, 6, 10), date(2024, 6, 11))])
    assert days == {date(2024, 6, 10) + timedelta(days=i) for i in range(9)}  # to 06-18


def test_the_skip_set_follows_the_grain(toy_ctx, toy_daily_ctx):
    e = event(date(2024, 6, 10), date(2024, 6, 11))
    assert with_events(toy_ctx, e).skip_weeks == frozenset(event_weeks([e]))
    assert with_events(toy_daily_ctx, e).skip_weeks == frozenset(event_days([e]))


def test_an_event_day_is_left_out_of_a_daily_baseline(toy_daily_ctx):
    ctx = with_events(toy_daily_ctx, event(date(2024, 6, 11), date(2024, 6, 12)))
    # 06-12 is an event day and 06-19 is in its seven-day buffer
    assert ctx.period.comparable(WED, skip=ctx.skip_weeks)[0] == date(2024, 6, 5)
    assert baseline_stage(inv_on(), ctx).baseline.excluded_weeks == 2


def test_an_alert_inside_an_event_is_in_event_and_outside_is_not(toy_ctx, toy_daily_ctx):
    e = event(WED, WED + timedelta(days=1))
    daily = with_events(toy_daily_ctx, e)
    assert in_event_week(inv_on(WED), daily)
    assert in_event_week(inv_on(WED + timedelta(days=1)), daily)
    assert not in_event_week(inv_on(WED + timedelta(days=2)), daily)  # no buffer here
    assert not in_event_week(inv_on(WED - timedelta(days=1)), daily)
    assert in_event_week(inv_on(WEEK25, "toy"), with_events(toy_ctx, e))


def test_an_alert_inside_an_event_is_judged_by_the_days_before_it(toy_daily_ctx):
    """The event's own days are not in the alert's past, so they are not skipped twice."""
    e = event(WED - timedelta(days=1), WED)
    ctx = with_events(toy_daily_ctx, e)
    before = baseline_stage(inv_on(), toy_daily_ctx).baseline
    assert baseline_stage(inv_on(), ctx).baseline.baseline == before.baseline


def checks_on(ctx, day=WED):
    return {c.check: c for c in validate_stage(inv_on(day), ctx).checks}


NOT_APPLIED = "the whole-week time-of-day check does not apply at daily grain"


def test_daily_completeness_flags_a_missing_day(broken_daily):
    ctx = broken_daily("DELETE FROM sales WHERE CAST(sold_at AS DATE) = DATE '2024-06-26'")
    check = checks_on(ctx)["completeness"]
    assert not check.passed and check.dates == [WED]
    assert "2024-06-26: 0 rows, expected about 2" in check.detail


def test_the_whole_week_time_of_day_check_does_not_apply_at_daily_grain(toy_daily_ctx, toy_ctx):
    daily = checks_on(toy_daily_ctx)["time_of_day"]
    assert daily.passed and NOT_APPLIED in daily.detail
    assert "week" not in daily.evidence.result
    inv = Investigation(dataset="toy", alert=Alert(metric="sales", week_start=WEEK25))
    weekly = next(c for c in validate_stage(inv, toy_ctx).checks if c.check == "time_of_day")
    assert weekly.detail == "each day's rows fall at the usual times of day"
    assert "week" in weekly.evidence.result


def test_daily_time_of_day_still_judges_the_day(broken_daily):
    ctx = broken_daily(
        "UPDATE sales SET sold_at = sold_at + INTERVAL 8 HOUR "
        "WHERE CAST(sold_at AS DATE) = DATE '2024-06-26'"
    )
    check = checks_on(ctx)["time_of_day"]
    assert not check.passed and check.dates == [WED] and NOT_APPLIED in check.detail


def test_daily_duplicates_look_at_the_day(broken_daily):
    ctx = broken_daily(
        "INSERT INTO sales SELECT * FROM sales WHERE CAST(sold_at AS DATE) = DATE '2024-06-25'"
    )
    assert checks_on(ctx, date(2024, 6, 25))["duplicates"].dates == [date(2024, 6, 25)]
    assert checks_on(ctx, WED)["duplicates"].passed  # the day before is not this day's problem


def test_daily_reconcile_reads_the_daily_dashboard(toy_daily_ctx, tmp_path):
    inv = reconcile_stage(inv_on(), toy_daily_ctx)
    assert inv.reconcile.dashboard == "sales_daily" and not inv.reconcile.mismatch
    assert list(inv.reconcile.official)[-1] == WED.isoformat()
    assert len(inv.reconcile.official) == 5

    sql = (toy.DAY_DIR / "dashboards" / "sales.sql").read_text(encoding="utf-8")
    broken = sql.replace(
        "GROUP BY 1",
        "AND NOT (CAST(sold_at AS DATE) = DATE '2024-06-26' AND region = 'north')\nGROUP BY 1",
    )
    (tmp_path / "sales.sql").write_text(broken, encoding="utf-8")
    changed = dataclasses.replace(toy_daily_ctx, dashboards_dir=tmp_path)
    assert reconcile_stage(inv_on(), changed).reconcile.mismatch
    other_day = reconcile_stage(inv_on(WED - timedelta(days=1)), changed).reconcile
    assert not other_day.mismatch


def test_dashboard_series_reads_eight_of_the_same_weekday(toy_daily_ctx):
    _, record, summary = call_tool(inv_on(), toy_daily_ctx, "dashboard_series", {}, 1)
    assert record.error is None and len(summary["values"]) == 8
    assert all(v is not None for v in summary["values"].values())


@pytest.mark.parametrize(
    ("fixture", "suffix"), [("toy_config", "_weekly"), ("toy_daily_config", "_daily")]
)
def test_the_simulated_context_names_the_datasets_own_dashboards(fixture, suffix, request):
    config = request.getfixturevalue(fixture)
    folder = toy.TOY_DIR if suffix == "_weekly" else toy.DAY_DIR
    owners = yaml.safe_load((folder / "context" / "owners.yaml").read_text(encoding="utf-8"))
    entries = background_changelog(config, owners, seed=1, n=200)
    named = {e["object"] for e in entries if e["object"].startswith("dashboard:")}
    assert named and all(o.endswith(suffix) for o in named)
    assert all(e["date"] <= "2024-07-28" for e in entries)
