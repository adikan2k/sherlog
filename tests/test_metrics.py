from datetime import date, timedelta

import duckdb
import pytest

from agent.context import open_context
from agent.load import load_dataset
from agent.metrics import MISSING, segment_totals, week_of, weekly_series
from tests import toy
from tests.toy import TOY_START


def test_week_of():
    assert week_of(date(2018, 5, 20)) == date(2018, 5, 14)  # a Sunday belongs to the week before
    assert week_of(date(2018, 5, 21)) == date(2018, 5, 21)  # a Monday is its own week


def test_weekly_counts(toy_ctx):
    metric = toy_ctx.config.metrics["sales"]
    series, evidence = weekly_series(toy_ctx.con, metric, TOY_START, TOY_START + timedelta(weeks=2))
    # days 0, 3, 6 / 9, 12 / 15, 18 carry the extra row
    assert [series[w].value for w in sorted(series)] == [143, 142, 142]
    assert "2024-01-01" in evidence.queries[0]  # dates are inlined so the query re-runs as is


def test_weeks_start_on_monday(toy_ctx):
    metric = toy_ctx.config.metrics["sales"]
    series, _ = weekly_series(toy_ctx.con, metric, TOY_START, TOY_START + timedelta(weeks=2))
    assert sorted(series) == [TOY_START + timedelta(weeks=i) for i in range(3)]
    assert all(week.weekday() == 0 for week in series)


def test_the_evidence_query_reruns(toy_ctx):
    metric = toy_ctx.config.metrics["takings"]
    series, evidence = weekly_series(toy_ctx.con, metric, TOY_START, TOY_START)
    rows = toy_ctx.con.execute(evidence.queries[0]).fetchall()
    assert rows[0][1] == series[TOY_START].num == 1430.0


def test_ratio_value_is_numerator_over_denominator(toy_ctx):
    metric = toy_ctx.config.metrics["late_share"]
    series, _ = weekly_series(toy_ctx.con, metric, TOY_START, TOY_START)
    week = series[TOY_START]
    assert week.den == 143
    assert week.value == pytest.approx(week.num / 143)


def test_empty_week_is_zero_for_counts_none_for_ratios(toy_ctx):
    after_the_data = TOY_START + timedelta(weeks=40)
    counts, _ = weekly_series(
        toy_ctx.con, toy_ctx.config.metrics["sales"], after_the_data, after_the_data
    )
    ratios, _ = weekly_series(
        toy_ctx.con, toy_ctx.config.metrics["late_share"], after_the_data, after_the_data
    )
    assert counts[after_the_data].value == 0
    assert ratios[after_the_data].value is None


def test_segments_add_up_to_the_total(toy_ctx):  # DESIGN 6.1 rule
    for name in ("sales", "takings"):
        metric = toy_ctx.config.metrics[name]
        total, _ = weekly_series(toy_ctx.con, metric, TOY_START, TOY_START)
        for dimension in metric.dimensions:
            segments, _ = segment_totals(
                toy_ctx.con, metric, dimension, TOY_START, TOY_START + timedelta(days=7)
            )
            assert sum(num for num, _ in segments.values()) == pytest.approx(total[TOY_START].num)


def test_segment_totals_by_region(toy_ctx):
    metric = toy_ctx.config.metrics["sales"]
    segments, _ = segment_totals(
        toy_ctx.con, metric, "region", TOY_START, TOY_START + timedelta(days=7)
    )
    assert segments == {"north": (73, None), "south": (42, None), "east": (28, None)}


def test_unknown_dimension_is_refused(toy_ctx):
    metric = toy_ctx.config.metrics["sales"]
    with pytest.raises(ValueError, match="sale_id"):
        segment_totals(toy_ctx.con, metric, "sale_id", TOY_START, TOY_START + timedelta(days=7))


def test_null_dimension_is_reported_as_missing(tmp_path, toy_config):  # Review Focus 3
    toy.write_toy_raw(tmp_path / "raw")
    csv_path = tmp_path / "raw" / "sales.csv"
    text = csv_path.read_text(encoding="utf-8")
    # blank out the region of the very first sale
    csv_path.write_text(text.replace("1,2024-01-01 12:00:00,north,", "1,2024-01-01 12:00:00,,", 1))
    load_dataset(toy_config, tmp_path / "raw", tmp_path / "t.duckdb")
    with open_context(tmp_path / "t.duckdb", toy_config, tmp_path) as ctx:
        segments, _ = segment_totals(
            ctx.con, ctx.config.metrics["sales"], "region", TOY_START, TOY_START + timedelta(days=7)
        )
    assert segments[MISSING] == (1, None)
    assert segments["north"] == (72, None)


def test_context_is_read_only(toy_ctx):
    with pytest.raises(duckdb.Error):
        toy_ctx.con.execute("CREATE TABLE x (i INTEGER)")
