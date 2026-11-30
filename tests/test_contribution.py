"""The calibrated contribution test (D-045)."""

from datetime import date, timedelta

import pytest

from agent.baseline import baseline_stage
from agent.contribution import contribution, contribution_distance, contributions
from agent.metrics import WeekValue
from agent.record import Alert, Investigation
from agent.scan import scan_stage
from tests import toy


def wv(num, den=None):
    return WeekValue(num=num, den=den, value=num if den is None else num / den)


def test_contribution_of_a_count(toy_config):
    m = toy_config.metrics["sales"]
    assert contribution(m, wv(50), wv(80), wv(170), wv(200)) == pytest.approx(-0.15)


def test_ratio_contributions_add_up_to_the_total_change(toy_config):
    m = toy_config.metrics["late_share"]
    now = {"a": wv(6, 40), "b": wv(9, 20)}
    base = {"a": wv(4, 40), "b": wv(5, 50)}
    total_now, total_base = wv(15, 60), wv(9, 90)
    parts = [contribution(m, now[s], base[s], total_now, total_base) for s in now]
    assert sum(parts) == pytest.approx((15 / 60 - 9 / 90) / (9 / 90))


def test_distance_none_when_history_is_flat():
    assert contribution_distance([0.01] * 15, 0.5) is None
    assert contribution_distance([0.01, 0.02] * 3, 0.5) is None  # too little history


def test_distance_of_an_outlier():
    hist = [0.0, 0.01, -0.01, 0.02, -0.02] * 3
    assert contribution_distance(hist, 0.2) > 10


def test_contributions_per_week(toy_config):
    m = toy_config.metrics["sales"]
    week0 = date(2024, 1, 1)
    weeks = [week0 + timedelta(weeks=i) for i in range(6)]
    segs = {"x": {w: wv(10) for w in weeks}, "y": {w: wv(30) for w in weeks}}
    segs["x"][weeks[5]] = wv(5)
    out = contributions(m, segs, weeks[5])
    assert out["x"] == pytest.approx(-5 / 40) and out["y"] == pytest.approx(0)


def scan(ctx):
    inv = Investigation(dataset="toy", alert=Alert(metric="sales", week_start=toy.WEEK25))
    return scan_stage(baseline_stage(inv, ctx), ctx).scan.findings


def test_a_planted_toy_drop_is_flagged_by_contribution(broken, monkeypatch):
    ctx = broken(toy.DROP_NORTH_70)
    monkeypatch.setattr(ctx.config.metrics["sales"], "contrib_k", 3.0)
    north = next(f for f in scan(ctx) if f.segment == "north")
    assert north.contrib < -0.2 and north.contrib_distance > 3.0 and north.contrib_flagged


def test_k_off_means_never_flagged(broken):
    ctx = broken(toy.DROP_NORTH_70)
    assert ctx.config.metrics["sales"].contrib_k is None  # the toy metrics leave it off
    assert not any(f.contrib_flagged for f in scan(ctx))


def test_olist_thresholds_live_in_config():
    from agent import paths
    from agent.config import load_config

    m = load_config(paths.dataset_dir("olist")).metrics
    assert (m["orders"].contrib_k, m["revenue"].contrib_k) == (5.0, None)
    assert (m["late_rate"].contrib_k, m["avg_delivery_days"].contrib_k) == (5.0, 4.5)
