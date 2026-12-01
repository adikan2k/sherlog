"""The calibrated share-shift test (D-057): a segment's share of the total, against its own
past share moves; only the 3 biggest share moves are judged; k comes from clean weeks."""

from datetime import date, timedelta

import pytest

from agent.baseline import baseline_stage
from agent.metrics import WeekValue
from agent.record import Alert, Investigation, SegmentFinding
from agent.scan import scan_stage
from agent.share import SHARE_TOP, flag_share_moves, share_history, share_moves
from tests import toy

WEEK0 = date(2024, 1, 1)
WEEKS = [WEEK0 + timedelta(weeks=i) for i in range(26)]
NOW = WEEKS[-1]


def wv(num, den=None):
    return WeekValue(num=num, den=den, value=num if den is None else num / den)


def market(swing=(), drop=None):
    """Two segments with a steady 40/60 split and a little noise; the whole market swings
    by the factors in `swing` (applied to the last weeks), and `drop` scales segment a now."""
    segs = {"a": {}, "b": {}}
    for i, w in enumerate(WEEKS):
        size = 100 * (1 + 0.03 * (i % 5))  # the market moves; the split barely does
        factor = swing[i - len(WEEKS)] if len(WEEKS) - i <= len(swing) else 1.0
        wobble = 0.005 * ((i * 7) % 3 - 1)
        segs["a"][w] = wv(size * factor * (0.40 + wobble))
        segs["b"][w] = wv(size * factor * (0.60 - wobble))
    if drop is not None:
        segs["a"][NOW] = wv(segs["a"][NOW].num * drop)
    return segs


def distance(m, segs):
    from agent.contribution import contribution_distance

    moves = share_moves(m, segs, NOW)
    hist = share_history(m, segs, NOW)
    past = [h["a"] for h in hist.values() if h.get("a") is not None]
    return moves["a"], contribution_distance(past, moves["a"])


def test_a_segment_losing_its_share_is_far_from_its_usual(toy_config):
    move, dist = distance(toy_config.metrics["sales"], market(drop=0.5))
    assert move < -0.1 and dist > 8


def test_a_market_wide_swing_moves_no_share(toy_config):
    # the whole market falls 35% this week: every level moves, no share does
    move, dist = distance(toy_config.metrics["sales"], market(swing=(0.65,)))
    assert abs(move) < 0.01 and dist < 3


def test_ratio_shares_are_of_the_denominator(toy_config):
    m = toy_config.metrics["late_share"]  # a ratio: shares are of the denominator (the mix)
    segs = {
        "a": {w: wv(5, 50) for w in WEEKS[:-1]} | {NOW: wv(5, 20)},
        "b": {w: wv(10, 50) for w in WEEKS[:-1]} | {NOW: wv(10, 50)},
    }
    assert share_moves(m, segs, NOW)["a"] == pytest.approx(20 / 70 - 0.5)


def finding(name, move, dist):
    return SegmentFinding(
        dimension="d",
        segment=name,
        value=1,
        baseline=1,
        change=0,
        low=0,
        high=0,
        distance=0,
        status="normal",
        impact=0,
        flagged=False,
        share_move=move,
        share_distance=dist,
    )


def test_only_the_three_biggest_share_moves_are_judged():
    found = [
        finding(n, m, d)
        for n, m, d in [
            ("big", -0.20, 6.0),
            ("mid", 0.12, 9.0),
            ("small", 0.10, 2.0),
            ("tiny", 0.001, 50.0),  # far from its usual, but it barely moved: not judged
            ("next", -0.11, 7.0),
        ]
    ]
    out = {f.segment: f.share_flagged for f in flag_share_moves(found, k=5.0)}
    assert SHARE_TOP == 3
    assert out == {"big": True, "mid": True, "small": False, "tiny": False, "next": True}


def test_k_off_means_never_flagged():
    out = flag_share_moves([finding("big", -0.3, 50.0)], k=None)
    assert not out[0].share_flagged


def scan(ctx):
    inv = Investigation(dataset="toy", alert=Alert(metric="sales", week_start=toy.WEEK25))
    return scan_stage(baseline_stage(inv, ctx), ctx).scan.findings


def test_a_planted_toy_drop_is_flagged_by_share(broken, monkeypatch):
    ctx = broken(toy.DROP_NORTH_70)
    monkeypatch.setattr(ctx.config.metrics["sales"], "share_k", 3.0)
    north = next(f for f in scan(ctx) if f.segment == "north")
    assert north.share_move < 0 and north.share_flagged and north.any_flag


def test_share_flag_alone_makes_b1plus_name_a_business_change(broken, monkeypatch):
    from agent.classify import classify_stage

    ctx = broken(toy.DROP_NORTH_70)
    inv = Investigation(dataset="toy", alert=Alert(metric="sales", week_start=toy.WEEK25))
    inv = scan_stage(baseline_stage(inv, ctx), ctx)
    north = next(f for f in inv.scan.findings if f.segment == "north")
    quiet = [  # every other flag off: only the share flag says something happened
        f.model_copy(
            update={"flagged": False, "contrib_flagged": False, "share_flagged": f is north}
        )
        for f in inv.scan.findings
    ]
    base = inv.baseline.model_copy(update={"status": "normal"})
    inv = inv.model_copy(
        update={"scan": inv.scan.model_copy(update={"findings": quiet}), "baseline": base}
    )
    c = classify_stage(inv, ctx).classification
    assert c.cause_type == "internal_business_change"


def test_olist_share_thresholds_live_in_config():
    from agent import paths
    from agent.config import load_config

    m = load_config(paths.dataset_dir("olist")).metrics
    # from the clean-week backtest (evals/results/share_backtest_olist.md), not the cases
    assert (m["orders"].share_k, m["revenue"].share_k) == (4.5, 8.0)
    assert (m["late_rate"].share_k, m["avg_delivery_days"].share_k) == (3.5, 3.5)
