import dataclasses

import pytest

from agent import scan as scan_module
from agent.baseline import baseline_stage
from agent.record import Alert, Investigation
from agent.scan import scan_stage, segment_push
from tests import toy

WEEK = "AND sold_at >= DATE '2024-06-24' AND sold_at < DATE '2024-07-01'"
EAST_40 = f"DELETE FROM sales WHERE region = 'east' AND sale_id % 10 < 4 {WEEK}"
HALF_OF_SOUTH_BY_STRATUM = (
    "DELETE FROM sales WHERE sale_id IN (SELECT sale_id FROM ("
    "SELECT sale_id, row_number() OVER (PARTITION BY late ORDER BY sale_id) AS rn "
    f"FROM sales WHERE region = 'south' {WEEK}) WHERE rn % 2 = 0)"
)


def scan(ctx, metric="sales"):
    inv = Investigation(dataset="toy", alert=Alert(metric=metric, week_start=toy.WEEK25))
    return scan_stage(baseline_stage(inv, ctx), ctx).scan


def flagged(result):
    return [(f.dimension, f.segment) for f in result.findings if f.flagged]


def test_scan_flags_the_planted_segment(broken):
    assert ("region", "north") in flagged(scan(broken(toy.DROP_NORTH_70)))


def test_scan_flags_a_small_segment_drop(broken):
    result = scan(broken(EAST_40))
    assert ("region", "east") in flagged(result)
    first = result.findings[0]
    assert first.flagged and first.impact >= scan_module.SCAN_MIN_IMPACT


def test_clean_week_flags_nothing(toy_ctx):
    assert flagged(scan(toy_ctx)) == []


def test_tiny_segments_are_not_scanned(broken, monkeypatch):
    monkeypatch.setattr(scan_module, "SCAN_MIN_SHARE", 0.5)
    result = scan(broken(EAST_40))
    assert {(f.dimension, f.segment) for f in result.findings} <= {
        ("region", "north"),
        ("channel", "web"),
        ("channel", "app"),
    }


def test_low_impact_moves_are_not_flagged(broken, monkeypatch):
    monkeypatch.setattr(scan_module, "SCAN_MIN_IMPACT", 0.5)
    assert flagged(scan(broken(EAST_40))) == []


def test_ratio_scan_uses_own_rate(toy_ctx, broken):
    # half of south's late sales and half of its on-time sales gone: south's own rate holds
    result = scan(broken(HALF_OF_SOUTH_BY_STRATUM), metric="late_share")
    south = next(f for f in result.findings if (f.dimension, f.segment) == ("region", "south"))
    assert south.change == 0.0 and not south.flagged
    # the toy's fixed every-fifth-sale late pattern already flags north on the clean week
    # (Task 11 saw the same wobble); the planted mix shift adds no region flag of its own
    clean = [s for d, s in flagged(scan(toy_ctx, metric="late_share")) if d == "region"]
    assert [s for d, s in flagged(result) if d == "region"] == clean


def test_scan_evidence_reruns(broken):
    ctx = broken(EAST_40)
    for evidence in scan(ctx).evidence:
        assert evidence.function == "agent.scan.judge_segments"
        for q in evidence.queries:
            ctx.con.execute(q).fetchall()


def test_order_is_deterministic(broken):
    ctx = broken(toy.DROP_NORTH_70)
    assert scan(ctx).findings == scan(ctx).findings


def with_push(ctx, value):
    return dataclasses.replace(ctx, config=ctx.config.model_copy(update={"scan_min_push": value}))


def test_segment_push_is_counted_in_the_totals_spreads():
    # a rate: its share times its change in points, over the total's spread in points
    assert segment_push("points", 0.4, 0.015, 0.003) == pytest.approx(2.0)
    # a count: its change over the total's baseline, over the total's relative spread
    assert segment_push("relative", 0.1, 1000.0, 0.05) == pytest.approx(2.0)
    assert segment_push("relative", 0.1, 1000.0, None) is None
    assert segment_push("relative", None, 1000.0, 0.05) is None
    assert segment_push("relative", 0.1, 1000.0, 0.0) == float("inf")


def test_a_segment_that_barely_moves_the_total_is_not_flagged(broken):
    """D-083: with the setting, a flagged segment must move the total by that many of its
    normal spreads; the planted north drop does, a demand of a thousand spreads does not."""
    ctx = broken(toy.DROP_NORTH_70)
    assert ("region", "north") in flagged(scan(with_push(ctx, 1.0)))
    assert flagged(scan(with_push(ctx, 1000.0))) == []


def test_the_setting_unset_leaves_the_scan_as_it_was(broken):
    ctx = broken(EAST_40)
    assert scan(with_push(ctx, None)) == scan(ctx)
