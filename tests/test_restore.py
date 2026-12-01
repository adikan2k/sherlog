"""The put-it-back test (D-042, D-046). Review Focus 1 is pinned here."""

from datetime import timedelta

import pytest

from agent.adjudicate import rerun
from agent.metrics import WeekValue
from agent.record import Alert, Pair
from agent.restore import restore, restored_total
from agent.runner import run_b1
from agent.tools import call_tool
from tests import toy

NORTH = Pair(dimension="region", segment="north")
WEB = Pair(dimension="channel", segment="web")
SOUTH = Pair(dimension="region", segment="south")
EAST = Pair(dimension="region", segment="east")


def b1(ctx, metric="sales", week=toy.WEEK25):
    return run_b1(Alert(metric=metric, week_start=week), ctx)


@pytest.fixture
def dropped(broken):
    ctx = broken(toy.DROP_NORTH_70)
    return ctx, b1(ctx)


def test_restoring_north_explains_the_north_drop(dropped):
    ctx, inv = dropped
    r, _ = restore(ctx, inv, [NORTH])
    assert r.verdict == "explains" and r.observed < r.baseline
    assert abs(r.restored_change) < abs(r.gap) / 4


def test_restoring_an_echo_alone_explains_only_part(dropped):
    # web holds 60% of north's removed rows, so restoring web closes part of the gap,
    # never all of it; restoring north closes all of it
    ctx, inv = dropped
    r, _ = restore(ctx, inv, [WEB])
    assert r.verdict == "explains_part"
    assert abs(r.restored_change) > abs(restore(ctx, inv, [NORTH])[0].restored_change)


def test_two_pairs_restore_jointly_without_double_counting(dropped):
    ctx, inv = dropped
    joint, _ = restore(ctx, inv, [NORTH, WEB])
    alone, _ = restore(ctx, inv, [NORTH])
    assert joint.verdict == "explains"
    # web rows outside north are untouched, so restoring both is close to restoring north
    assert joint.restored == pytest.approx(alone.restored, rel=0.05)


def test_ratio_restore_puts_back_mix_and_within(broken):
    ctx = broken(toy.MIX_SHIFT_70)
    inv = b1(ctx, metric="late_share")
    r, _ = restore(ctx, inv, [SOUTH, EAST])
    assert r.verdict in ("explains", "explains_part")
    assert abs(r.restored_change) < abs(r.gap)


def test_cannot_run_without_baseline_rows(dropped):  # Review Focus 1
    ctx, inv = dropped
    r, _ = restore(ctx, inv, [Pair(dimension="region", segment="mars")])
    assert r.verdict == "cannot_run" and "baseline" in r.reason


def test_cannot_run_with_too_little_history(toy_ctx):  # Review Focus 1
    inv = b1(toy_ctx, week=toy.TOY_START + timedelta(weeks=5))
    r, _ = restore(toy_ctx, inv, [NORTH])
    assert r.verdict == "cannot_run" and "history" in r.reason


def test_restored_total_with_zero_denominator(toy_config):  # Review Focus 1
    m = toy_config.metrics["late_share"]
    observed = WeekValue(num=5, den=10, value=0.5)
    matched = WeekValue(num=5, den=10, value=0.5)
    nothing = WeekValue(num=0, den=0, value=None)
    assert restored_total(m, observed, matched, nothing) is None


def test_put_it_back_tool_and_its_evidence_re_runs(dropped):
    ctx, inv = dropped
    inv, call, summary = call_tool(
        inv, ctx, "put_it_back", {"pairs": [{"dimension": "region", "segment": "north"}]}, 1
    )
    assert call.error is None and summary["verdict"] == "explains"
    assert rerun(inv, ctx, call.evidence_id)


def test_put_it_back_refuses_an_unknown_dimension(dropped):
    ctx, inv = dropped
    _, call, summary = call_tool(
        inv, ctx, "put_it_back", {"pairs": [{"dimension": "(SELECT 1)", "segment": "x"}]}, 1
    )
    assert summary is None and "dimension" in call.error


def test_restore_records_how_much_of_the_total_the_pairs_cover(dropped):
    ctx, inv = dropped
    north, _ = restore(ctx, inv, [NORTH])
    whole, _ = restore(ctx, inv, [WEB, Pair(dimension="channel", segment="app")])
    assert north.share == pytest.approx(0.5, abs=0.02)  # north is half the toy shop
    assert whole.share == pytest.approx(1.0)  # both channels are the whole shop


BROAD_30 = (
    "DELETE FROM sales WHERE sale_id % 10 < 3 "
    "AND sold_at >= DATE '2024-06-24' AND sold_at < DATE '2024-07-01'"
)


def test_a_big_part_of_a_broad_drop_explains_only_part(broken):
    # north + south + web hold 95% of the shop: putting them back restores the total
    # into its band, but the rest (east's app sales) fell by the same 30%: nothing specific
    ctx = broken(BROAD_30)
    r, _ = restore(ctx, b1(ctx), [NORTH, SOUTH, WEB])
    assert r.verdict == "explains_part" and r.rest_change < -0.2


def test_a_real_cause_leaves_the_rest_normal(dropped):
    ctx, inv = dropped
    r, _ = restore(ctx, inv, [NORTH])
    assert r.verdict == "explains" and abs(r.rest_change) < 0.05


def test_a_claim_covering_the_whole_total_never_fully_explains(dropped):
    ctx, inv = dropped
    r, _ = restore(ctx, inv, [WEB, Pair(dimension="channel", segment="app")])
    assert r.rest_change is None and r.verdict != "explains"


# D-071: the scan's own put-back number, shared by the lead test and the flag rule (D-072)


def test_closes_half():
    from agent.restore import closes_half

    assert closes_half(-0.04, -0.10) and closes_half(0.0, 0.0)
    assert not closes_half(-0.06, -0.10) and not closes_half(0.001, 0.0)
    assert not closes_half(None, -0.1) and not closes_half(-0.01, None)


def finding_of(inv, segment):
    return next(f for f in inv.scan.findings if f.segment == segment)


def test_single_restored_change_matches_the_put_it_back_tool(dropped):
    # the scan's arithmetic and restore()'s SQL agree for one segment
    ctx, inv = dropped
    result, _ = restore(ctx, inv, [NORTH])
    assert finding_of(inv, "north").restored_change == pytest.approx(result.restored_change)


def test_single_restored_change_handles_a_segment_gone_in_the_alert_week(broken):
    ctx = broken(
        "DELETE FROM sales WHERE region = 'north' "
        "AND sold_at >= DATE '2024-06-24' AND sold_at < DATE '2024-07-01'"
    )
    north = finding_of(b1(ctx), "north")
    assert north.restored_change is not None and abs(north.restored_change) < 0.05


def test_single_restored_change_is_none_without_baseline_rows(toy_config):
    from agent.restore import single_restored_change

    week = toy.WEEK25
    base = [week - timedelta(weeks=i) for i in range(1, 5)]
    segments = {
        "a": {w: WeekValue(num=10.0, den=None, value=10.0) for w in [*base, week]},
        "x": {week: WeekValue(num=5.0, den=None, value=5.0)},
    }
    m = toy_config.metrics["sales"]
    assert single_restored_change(m, segments, "x", week, 10.0) is None
    assert single_restored_change(m, segments, "a", week, 10.0) == pytest.approx(0.5)
    assert single_restored_change(m, segments, "a", week, None) is None


def test_single_restored_change_is_none_when_the_denominator_is_zero(toy_config):
    from agent.restore import single_restored_change

    week = toy.WEEK25
    base = [week - timedelta(weeks=i) for i in range(1, 5)]
    segments = {"a": {w: WeekValue(num=0.0, den=0.0, value=None) for w in [*base, week]}}
    m = toy_config.metrics["late_share"]
    assert single_restored_change(m, segments, "a", week, 0.1) is None
