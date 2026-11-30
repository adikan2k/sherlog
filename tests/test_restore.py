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
