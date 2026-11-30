from datetime import date, timedelta

import pytest

from agent.baseline import baseline_stage, judge_week
from agent.record import Alert, Investigation
from tests.toy import TOY_START

START = date(2024, 1, 1)
WOBBLE = [
    100,
    104,
    98,
    101,
    97,
    103,
    99,
    102,
    100,
    96,
    105,
    100,
    98,
    102,
    101,
    99,
    103,
    97,
    100,
    104,
]


def _series(values, start=START):
    return {start + timedelta(weeks=i): v for i, v in enumerate(values)}


def week(n):
    return START + timedelta(weeks=n)


def test_clean_week_is_no_real_change():
    r = judge_week(_series(WOBBLE + [101]), week(20), "relative", START)
    # weeks 0-3 have no four earlier weeks of their own, so 16 weeks of history
    assert r.status == "no_real_change" and r.n_history == 16
    assert r.low < r.change < r.high


def test_big_drop_is_moved():
    r = judge_week(_series(WOBBLE + [60]), week(20), "relative", START)
    # weeks 16-19 are 103, 97, 100, 104, so the baseline is their median, 101.5
    assert r.baseline == 101.5
    assert r.status == "moved" and r.change == pytest.approx(60 / 101.5 - 1) and r.distance > 3


def test_big_rise_is_moved_too():
    r = judge_week(_series(WOBBLE + [150]), week(20), "relative", START)
    assert r.status == "moved" and r.change > r.high


def test_too_little_history():
    r = judge_week(_series(WOBBLE[:15] + [60]), week(15), "relative", START)
    assert r.status == "too_little_history" and r.low is None and r.n_history == 11


def test_weeks_before_data_start_are_not_history():
    # same 21 weeks, but the data is declared to start at week 5: history is weeks 9-19 only
    r = judge_week(_series(WOBBLE + [101]), week(20), "relative", week(5))
    assert r.status == "too_little_history" and r.n_history == 11


def test_only_the_last_twenty_weeks_count():
    r = judge_week(_series([100] * 10 + WOBBLE + [101]), week(30), "relative", START)
    assert r.n_history == 20


def test_zero_spread_is_defined():  # Review Focus 5
    r = judge_week(_series([100] * 21), week(20), "relative", START)
    assert r.status == "no_real_change" and r.distance is None and r.spread == 0


def test_zero_spread_with_any_change_is_moved():  # Review Focus 5
    r = judge_week(_series([100] * 20 + [101]), week(20), "relative", START)
    assert r.status == "moved" and r.distance is None


def test_ratio_week_with_no_data_is_too_little_history():
    rates = [0.05 + 0.002 * (i % 3) for i in range(20)]
    r = judge_week(_series(rates + [None]), week(20), "points", START)
    assert r.status == "too_little_history" and r.value is None


def test_points_change_is_a_difference():
    rates = [0.05 + 0.002 * (i % 3) for i in range(20)]
    r = judge_week(_series(rates + [0.15]), week(20), "points", START)
    assert r.change_as == "points"
    assert r.change == pytest.approx(0.15 - r.baseline)
    assert r.status == "moved"


def test_zero_baseline_week_is_not_usable_for_relative():
    values = [0, 0, 0, 0] + WOBBLE
    r = judge_week(_series(values + [101]), week(24), "relative", START)
    # history is weeks 4-23. Week 4's baseline is median(0, 0, 0, 0) = 0 and week 5's is
    # median(0, 0, 0, 100) = 0, so both drop out. Week 6's is median(0, 0, 100, 104) = 50.
    assert r.n_history == 18


def test_stage_fills_the_record(toy_ctx):
    alert = Alert(metric="sales", week_start=TOY_START + timedelta(weeks=25))
    inv = baseline_stage(Investigation(dataset="toy", alert=alert), toy_ctx)
    assert inv.baseline.status == "no_real_change"
    assert inv.baseline.evidence[0].function == "agent.stats.robust_band"
    assert inv.baseline.value == 142


def test_stage_evidence_query_reruns(toy_ctx):
    alert = Alert(metric="sales", week_start=TOY_START + timedelta(weeks=25))
    inv = baseline_stage(Investigation(dataset="toy", alert=alert), toy_ctx)
    rows = toy_ctx.con.execute(inv.baseline.evidence[0].queries[0]).fetchall()
    assert rows[-1][1] == 142  # the last row is the alert week
