from agent.record import Alert, Investigation
from agent.validate import (
    TOD_MAX_TVD_DAY,
    TOD_MAX_TVD_WEEK,
    precision_failures,
    tod_failures,
    tvd,
    validate_stage,
)
from tests.toy import WED, WEEK25

ORDER = ["pipeline_log", "completeness", "duplicates", "units", "time_of_day", "precision"]


def failed(ctx, metric="sales"):
    inv = Investigation(dataset="toy", alert=Alert(metric=metric, week_start=WEEK25))
    return {c.check for c in validate_stage(inv, ctx).checks if not c.passed}


def test_order_of_checks(toy_ctx):
    inv = Investigation(dataset="toy", alert=Alert(metric="sales", week_start=WEEK25))
    assert [c.check for c in validate_stage(inv, toy_ctx).checks] == ORDER


def test_clean_week_passes_the_new_checks(toy_ctx):
    assert failed(toy_ctx) == set()


def test_partial_day_fails_time_of_day(broken):
    # the toy sells only at noon; moving Wednesday's sales to 03:00 stands in for a lost afternoon
    sql = (
        "UPDATE sales SET sold_at = CAST(CAST(sold_at AS DATE) AS TIMESTAMP) + INTERVAL 3 HOUR "
        f"WHERE CAST(sold_at AS DATE) = DATE '{WED}'"
    )
    assert failed(broken(sql)) == {"time_of_day"}


def test_timezone_shift_fails_time_of_day(broken):
    sql = f"UPDATE sales SET sold_at = sold_at + INTERVAL 13 HOUR WHERE sold_at >= DATE '{WED}'"
    assert "time_of_day" in failed(broken(sql))


def test_truncation_fails_precision(broken):
    sql = (
        "UPDATE sales SET amount = amount + 0.5; "
        f"UPDATE sales SET amount = floor(amount) WHERE sold_at >= DATE '{WED}'"
    )
    assert failed(broken(sql), "takings") == {"precision"}


def test_precision_not_judged_when_values_are_whole(toy_ctx):
    assert "precision" not in failed(toy_ctx, "takings")


USUAL = {0: 0.05, 1: 0.22, 2: 0.38, 3: 0.35}  # Olist's real spread, roughly


def test_a_lost_afternoon_fails_on_its_own_day():
    lost = {0: 0.18, 1: 0.82, 2: 0.0, 3: 0.0}
    assert tvd(lost, USUAL) > TOD_MAX_TVD_DAY
    assert tod_failures(lost, USUAL, rows=60, expected_rows=250)


def test_a_three_hour_shift_fails_only_pooled_over_the_week():
    shifted = {0: 0.20, 1: 0.13, 2: 0.30, 3: 0.37}  # about +3 hours: distance 0.17
    assert not tod_failures(shifted, USUAL, rows=250, expected_rows=250)  # one day: noise-sized
    assert tod_failures(shifted, USUAL, rows=1750, expected_rows=250, limit=TOD_MAX_TVD_WEEK)


def test_ordinary_wobble_and_tiny_days_pass():
    wobble = {0: 0.06, 1: 0.21, 2: 0.39, 3: 0.34}
    assert not tod_failures(wobble, USUAL, rows=250, expected_rows=250)
    assert not tod_failures({0: 1.0}, USUAL, rows=10, expected_rows=10)  # too few rows


def test_precision_failures():
    assert precision_failures(usual=0.71, today=0.0)
    assert not precision_failures(usual=0.71, today=0.60)
    assert not precision_failures(usual=0.05, today=0.0)  # values are usually whole
