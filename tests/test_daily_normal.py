"""Which periods are "normal" (D-080, plan task 3): a day is compared with the same weekday in
earlier weeks, known event days left out, and every stage uses the same four days."""

import dataclasses
from datetime import date, timedelta

import pytest

from agent.attribute import attribute_stage
from agent.baseline import baseline_stage, judge_week
from agent.contribution import contributions
from agent.metrics import weekly_segments, weekly_series
from agent.period import Period
from agent.record import Alert, Investigation, Pair
from agent.restore import restore, single_restored_change
from agent.scan import scan_stage
from agent.share import share_moves
from agent.stats import median
from agent.tools import call_tool
from tests.toy import WED

DAY = Period("day")
NORTH_70 = (
    "DELETE FROM sales WHERE region = 'north' AND sale_id % 10 < 7 "
    "AND CAST(sold_at AS DATE) = DATE '2024-06-26'"
)
SKIPPED = date(2024, 6, 12)


def weds(*weeks_back):
    return [WED - timedelta(weeks=i) for i in weeks_back]


def inv_on(day=WED, metric="sales"):
    return Investigation(dataset="toy_daily", alert=Alert(metric=metric, week_start=day))


def count(ctx, day, where="TRUE"):
    sql = f"SELECT COUNT(*) FROM sale_facts WHERE sold_on = ? AND {where}"
    return ctx.con.execute(sql, [day]).fetchall()[0][0]


def skipping(ctx, *days):
    """The same context with these days as event days."""

    class Ctx(type(ctx)):
        skip_weeks = frozenset(days)

    return Ctx(**{f.name: getattr(ctx, f.name) for f in dataclasses.fields(ctx)})


def test_the_daily_baseline_is_the_median_of_four_wednesdays(toy_daily_ctx, broken_daily):
    expected = median([count(toy_daily_ctx, d) for d in weds(1, 2, 3, 4)])
    assert baseline_stage(inv_on(), toy_daily_ctx).baseline.baseline == expected
    no_tuesdays = broken_daily("DELETE FROM sales WHERE isodow(sold_at) = 2")
    assert baseline_stage(inv_on(), no_tuesdays).baseline.baseline == expected


def test_the_daily_band_learns_from_twenty_wednesdays(toy_daily_ctx):
    b = baseline_stage(inv_on(), toy_daily_ctx).baseline
    assert b.status == "no_real_change" and b.n_history == 20


def test_a_one_day_drop_moved_that_day_and_not_the_next(broken_daily):
    ctx = broken_daily(NORTH_70)
    assert baseline_stage(inv_on(), ctx).baseline.status == "moved"
    assert baseline_stage(inv_on(WED + timedelta(days=1)), ctx).baseline.status == "no_real_change"


def test_a_skipped_day_is_replaced_for_baseline_contribution_and_share(toy_daily_ctx):
    ctx = skipping(toy_daily_ctx, SKIPPED)
    m = ctx.config.metrics["sales"]
    used = weds(1, 3, 4, 5)  # 06-12, two weeks back, is left out
    assert DAY.comparable(WED, skip=ctx.skip_weeks) == used

    b = baseline_stage(inv_on(), ctx).baseline
    assert b.baseline == median([count(ctx, d) for d in used])
    assert b.excluded_weeks == 1  # and the band's history leaves it out as well

    first = WED - timedelta(weeks=10)
    segments, _ = weekly_segments(ctx.con, m, "region", first, WED, DAY)
    here = contributions(m, segments, WED, period=DAY, skip=ctx.skip_weeks)
    north, total = (median([count(ctx, d, w) for d in used]) for w in ("region = 'north'", "TRUE"))
    now = count(ctx, WED, "region = 'north'")
    assert here["north"] == pytest.approx((now - north) / total)

    moved = share_moves(m, segments, WED, period=DAY, skip=ctx.skip_weeks)
    usual = median([count(ctx, d, "region = 'north'") / count(ctx, d) for d in used])
    assert moved["north"] == pytest.approx(now / count(ctx, WED) - usual)


def test_a_skipped_day_is_not_put_back(broken_daily):
    ctx = skipping(broken_daily(NORTH_70), SKIPPED)
    inv = baseline_stage(inv_on(), ctx)
    result, evidence = restore(ctx, inv, [Pair(dimension="region", segment="north")])
    north = "region = 'north'"
    usual = median([count(ctx, d, north) for d in weds(1, 3, 4, 5)])
    assert result.restored == count(ctx, WED) - count(ctx, WED, north) + usual
    assert "2024-05-22" in evidence.queries[0]  # reads as far back as the fifth Wednesday

    m = ctx.config.metrics["sales"]
    segments, _ = weekly_segments(ctx.con, m, "region", WED - timedelta(weeks=10), WED, DAY)
    single = single_restored_change(
        m, segments, "north", WED, inv.baseline.baseline, DAY, ctx.skip_weeks
    )
    assert single == pytest.approx(result.restored_change)


def test_fewer_than_four_clean_wednesdays_is_too_little_history(broken_daily):
    ctx = skipping(broken_daily(NORTH_70), *weds(*range(1, 19)))
    inv = baseline_stage(inv_on(), ctx)
    assert inv.baseline.status == "too_little_history" and inv.baseline.baseline is None
    inv = scan_stage(inv, ctx)
    assert not any(f.any_flag for f in inv.scan.findings)
    assert attribute_stage(inv, ctx).attribution is None
    result, _ = restore(ctx, inv, [Pair(dimension="region", segment="north")])
    assert result.verdict == "cannot_run"
    _, call, summary = call_tool(inv, ctx, "mix_within", {"dimension": "region"}, 1)
    assert summary is None and "too little history" in call.error


def test_daily_attribution_uses_the_four_wednesdays_not_28_days(broken_daily):
    ctx = broken_daily(NORTH_70)
    inv = attribute_stage(baseline_stage(inv_on(), ctx), ctx)
    top = inv.attribution.ranked[0]
    assert (top.dimension, top.segment) == ("region", "north")
    assert top.explained_share >= 0.9
    evidence = next(e for e in inv.attribution.evidence if e.label.startswith("region"))
    usual, now = evidence.result["north"]
    assert usual == sum(count(ctx, d, "region = 'north'") for d in weds(1, 2, 3, 4)) / 4
    assert now == count(ctx, WED, "region = 'north'")
    # every recorded query re-runs to what the cells were built from
    assert len(evidence.queries) == 5


def test_daily_ratio_attribution_pools_the_four_wednesdays(toy_daily_ctx):
    inv = baseline_stage(inv_on(metric="late_share"), toy_daily_ctx)
    inv = attribute_stage(inv, toy_daily_ctx)
    evidence = next(e for e in inv.attribution.evidence if e.label.startswith("region"))
    assert evidence.result["north"][1] == sum(
        count(toy_daily_ctx, d, "region = 'north'") for d in weds(1, 2, 3, 4)
    )


def test_mix_within_agrees_with_attribution(broken_daily):
    ctx = broken_daily(NORTH_70)
    inv = baseline_stage(inv_on(), ctx)
    _, _, summary = call_tool(inv, ctx, "mix_within", {"dimension": "region"}, 1)
    share = attribute_stage(inv, ctx).attribution.ranked[0].explained_share
    assert summary["segments"]["north"]["explained_share"] == pytest.approx(share)


def test_the_scan_finds_the_days_segment(broken_daily):
    ctx = broken_daily(NORTH_70)
    inv = scan_stage(baseline_stage(inv_on(), ctx), ctx)
    assert "north" in [f.segment for f in inv.scan.findings if f.flagged]
    top = next(f for f in inv.scan.findings if f.segment == "north")
    assert top.restored_change == pytest.approx(0, abs=0.06)


def test_segment_history_judges_the_day_by_its_own_weekday(broken_daily):
    ctx = broken_daily(NORTH_70)
    args = {"dimension": "region", "segment": "north"}
    _, _, summary = call_tool(baseline_stage(inv_on(), ctx), ctx, "segment_history", args, 1)
    assert summary["status"] == "moved"
    assert list(summary["weeks"])[-1] == WED.isoformat()
    assert all(date.fromisoformat(d).weekday() == 2 for d in summary["weeks"])


def test_weeks_ignore_the_skip_set_in_their_baseline(toy_ctx):
    m = toy_ctx.config.metrics["sales"]
    monday = date(2024, 6, 24)
    series, _ = weekly_series(toy_ctx.con, m, monday - timedelta(weeks=24), monday)
    values = {w: v.value for w, v in series.items()}
    start = toy_ctx.config.data_start
    plain = judge_week(values, monday, "relative", start)
    skip = frozenset(monday - timedelta(weeks=i) for i in (1, 2))
    assert judge_week(values, monday, "relative", start, skip=skip) == plain
