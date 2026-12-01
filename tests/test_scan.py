from agent import scan as scan_module
from agent.baseline import baseline_stage
from agent.record import Alert, Investigation
from agent.scan import scan_stage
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


# D-072: when the total is inside its band, a flag counts only if it accounts for the move


def baseline_result(status, change):
    from agent.record import BaselineResult

    return BaselineResult(
        status=status,
        value=1.0,
        baseline=1.0,
        change=change,
        change_as="relative",
        centre=0.0,
        spread=0.1,
        low=-0.2,
        high=0.2,
        distance=0.0,
        n_history=20,
        evidence=[],
    )


def flagged_with(restored_change):
    from tests.test_share import finding

    return finding("a", 0.1, 2.0).model_copy(
        update={"flagged": True, "restored_change": restored_change}
    )


def test_an_in_band_flag_that_does_not_account_is_ignored():
    from agent.scan import account_for_move

    out = account_for_move([flagged_with(0.05)], baseline_result("no_real_change", 0.001))
    assert out[0].accounts is False and not out[0].any_flag


def test_an_in_band_flag_that_accounts_still_counts():
    from agent.scan import account_for_move

    out = account_for_move([flagged_with(0.0004)], baseline_result("no_real_change", -0.03))
    assert out[0].accounts is True and out[0].any_flag


def test_outside_the_band_nothing_changes():
    # Review Focus 5
    from agent.scan import account_for_move

    out = account_for_move([flagged_with(0.05)], baseline_result("moved", -0.4))
    assert out[0].accounts is None and out[0].any_flag


def test_without_a_put_back_number_the_flag_stands():
    from agent.scan import account_for_move

    out = account_for_move([flagged_with(None)], baseline_result("no_real_change", 0.0))
    assert out[0].accounts is None and out[0].any_flag
