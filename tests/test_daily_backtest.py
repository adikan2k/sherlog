"""The backtest at daily grain, the band chooser and the false-alarm budget (D-080, task 7)."""

import dataclasses
from datetime import date, timedelta

import pytest

from agent.baseline import baseline_stage
from agent.config import DatasetConfig
from agent.record import Alert, Investigation
from agent.scan import SCAN_BAND_K, scan_stage
from agent.stats import BAND_K
from agent.tools import call_tool
from evals.backtest import (
    BAND_GRID,
    K_BUDGET,
    SCAN_GRID,
    SIZE_GRID,
    BacktestResult,
    BacktestRow,
    backtest,
    bands_note,
    choose_bands,
    choose_k,
    lead_backtest,
)
from evals.recipes import ExcludedWindow, load_eval_config
from tests import toy
from tests.toy import WED

EVAL = load_eval_config(toy.DAY_DIR / "eval.yaml")
DROP = (
    "DELETE FROM sales WHERE region = 'north' AND sale_id % 10 < 7 "
    "AND CAST(sold_at AS DATE) = DATE '2024-06-26'"
)


def with_config(ctx, **changes):
    return dataclasses.replace(ctx, config=ctx.config.model_copy(update=changes))


def test_daily_backtest_judges_every_day(toy_daily_ctx):
    rows = [r for r in backtest(toy_daily_ctx, EVAL, with_checks=False).rows if r.metric == "sales"]
    assert [r.week for r in rows] == [toy.TOY_START + timedelta(days=i) for i in range(30 * 7)]
    judged = [r for r in rows if r.status != "too_little_history"]
    assert len(judged) >= 14 * 7  # 12 weeks of history, each with 4 weeks behind it
    assert not [r for r in judged if r.status == "moved"]


def test_a_planted_day_is_flagged_and_the_days_around_it_are_not(broken_daily):
    result = backtest(broken_daily(DROP), EVAL)
    flagged = {r.week for r in result.rows if r.metric == "sales" and r.flagged}
    assert WED in flagged
    assert not flagged & {WED - timedelta(days=1), WED + timedelta(days=1)}


def test_an_excluded_window_covers_its_own_days_only(toy_daily_ctx):
    window = ExcludedWindow(start=WED, end=WED, reason="test event")
    config = EVAL.model_copy(update={"exclude_weeks": [window]})
    result = backtest(toy_daily_ctx, config, with_checks=False)
    assert {r.week for r in result.rows if r.excluded_reason} == {WED}


def test_the_daily_lead_backtest_scores_each_day(broken_daily):
    rows = lead_backtest(broken_daily(DROP), EVAL).rows
    top = max((r for r in rows if r.metric == "sales"), key=lambda r: r.lead_stat)
    assert (top.week, top.segment) == (WED, "region=north")


def row(distance, scan=None, metric="m", period="p", push=float("inf"), **kw):
    """A judged quiet day; its furthest segment, if any, moves the total by `push` spreads."""
    kw.setdefault("scan_sizes", [[scan, push]] if scan else [])
    return BacktestRow(
        metric=metric,
        week=date(2024, 1, 1),
        status="no_real_change",
        failed_checks=[],
        period=period,
        excluded_reason=None,
        band_distance=distance,
        scan_distance=scan,
        **kw,
    )


def test_choose_bands_takes_the_smallest_that_fits():
    # of 100 quiet days, 10 reach 2.8 spreads, 4 reach 3.2 and none more: 3.0 is the first
    # band with at most 5%. With it, 4 are flagged already, so the scan may add only one:
    # 6 segments reach 3.8 and 1 reaches 4.5, so 4.0 is the first scan band that fits.
    rows = [row(3.2, 0.0)] * 4 + [row(2.8, 0.0)] * 6 + [row(1.0, 3.8)] * 5 + [row(1.0, 4.5)]
    rows += [row(1.0, 0.0)] * 84
    band, scan, size, table = choose_bands(BacktestResult(rows=rows), 0.05)
    assert (band, scan, size) == (3.0, 4.0, None)
    assert "| m | p | 100 |" in table and "10.0%" in table and "4.0%" in table


def test_choose_bands_needs_every_metric_and_period_within_budget():
    quiet = [row(1.0, 0.0)] * 100
    noisy = [row(3.2, 0.0, period="q")] * 10 + [row(1.0, 0.0, period="q")] * 90
    band, _, _, _ = choose_bands(BacktestResult(rows=quiet + noisy), 0.05)
    assert band == 3.5


def test_choose_bands_gives_none_when_nothing_fits():
    rows = [row(99.0, 99.0)] * 10
    assert choose_bands(BacktestResult(rows=rows), 0.05)[:2] == (None, None)


def test_a_band_that_fits_only_without_the_scan_is_not_a_choice():
    """A pair the scan breaks is no pair: half an answer would be written into a dataset's
    config, and the unset half falls back to the weekly constant (final review)."""
    rows = [row(1.0, 9.0)] * 10 + [row(1.0, 0.0)] * 90
    assert choose_bands(BacktestResult(rows=rows), 0.05)[:2] == (None, None)


def test_the_note_says_what_to_do_and_never_suggests_half_an_answer():
    fits = bands_note(3.0, 4.0, 0.05)
    assert "band_k 3, scan_band_k 4" in fits and "dataset.yaml" in fits and "5%" in fits
    none = bands_note(None, None, 0.05)
    assert "No pair" in none and "5%" in none
    assert "dataset.yaml" not in none and "None" not in none


def test_choose_bands_leaves_out_excluded_and_unjudged_days():
    rows = [row(1.0, 0.0)] * 20
    rows += [row(99.0, 99.0).model_copy(update={"excluded_reason": "storm"})] * 5
    rows += [row(99.0, 99.0).model_copy(update={"status": "too_little_history"})] * 5
    assert choose_bands(BacktestResult(rows=rows), 0.05)[0] == BAND_GRID[0]


def test_the_backtest_records_how_far_each_day_was(broken_daily):
    result = backtest(broken_daily(DROP), EVAL, with_checks=False)
    day = next(r for r in result.rows if r.metric == "sales" and r.week == WED)
    assert day.band_distance > BAND_K and day.scan_distance > SCAN_BAND_K
    assert SCAN_GRID == sorted(SCAN_GRID) and BAND_GRID == sorted(BAND_GRID)


def test_the_budget_is_a_dataset_setting(toy_config):
    assert toy_config.false_alarm_budget == K_BUDGET
    rows = [row(1.0).model_copy(update={"max_contrib": 3.0})] * 6
    rows += [row(1.0).model_copy(update={"max_contrib": 0.0})] * 94
    assert choose_k(BacktestResult(rows=rows), "max_contrib")[0] == {"m": 2.0}  # 6% of 10%
    assert choose_k(BacktestResult(rows=rows), "max_contrib", budget=0.05)[0] == {"m": 3.5}


def status(ctx):
    inv = Investigation(dataset="toy_daily", alert=Alert(metric="sales", week_start=WED))
    return baseline_stage(inv, ctx).baseline


def test_an_unset_band_uses_the_constant_and_a_set_one_is_used(broken_daily):
    ctx = broken_daily(DROP)
    default = status(ctx)
    assert ctx.config.band_k is None and default.status == "moved"
    half = (default.high - default.centre) / BAND_K
    assert default.high == pytest.approx(default.centre + BAND_K * half)
    wide = status(with_config(ctx, band_k=default.distance + 1))
    assert wide.status == "no_real_change"
    assert status(with_config(ctx, band_k=BAND_K)) == default


def test_the_scan_and_segment_history_use_the_datasets_scan_band(broken_daily):
    ctx = broken_daily(DROP)
    inv = baseline_stage(
        Investigation(dataset="toy_daily", alert=Alert(metric="sales", week_start=WED)), ctx
    )
    args = {"dimension": "region", "segment": "north"}

    def north(c):
        found = next(f for f in scan_stage(inv, c).scan.findings if f.segment == "north")
        return found.status, call_tool(inv, c, "segment_history", args, 1)[2]["status"]

    assert north(ctx) == ("moved", "moved")
    assert north(with_config(ctx, scan_band_k=50.0)) == ("no_real_change", "no_real_change")


def test_the_settings_load_from_the_dataset_file(toy_daily_config):
    data = toy_daily_config.model_dump()
    set_ = {"band_k": 3.5, "scan_band_k": 5.0, "false_alarm_budget": 0.05}
    config = DatasetConfig.model_validate({**data, **set_})
    assert (config.band_k, config.scan_band_k, config.false_alarm_budget) == (3.5, 5.0, 0.05)


def test_a_size_rule_is_chosen_only_when_the_scan_needs_it():
    """D-083: 10 of 100 quiet days have a segment far outside its band that barely moves the
    total (0.3 spreads). No scan band keeps them within 5%; a push of 0.5 does."""
    small = [row(1.0, 9.0, scan_sizes=[[9.0, 0.3]])] * 10
    rows = small + [row(1.0, 0.0)] * 90
    band, scan, size, table = choose_bands(BacktestResult(rows=rows), 0.05)
    assert (band, scan, size) == (BAND_GRID[0], SCAN_GRID[0], SIZE_GRID[1])
    assert "push 0.5" in table
    quiet = [row(1.0, 0.0)] * 100
    assert choose_bands(BacktestResult(rows=quiet), 0.05)[2] is None


def test_the_note_names_the_size_rule_when_it_is_chosen():
    assert "scan_min_push 1" in bands_note(3.5, 4.0, 0.05, 1.0)
    assert "scan_min_push" not in bands_note(3.5, 4.0, 0.05, None)


def test_the_backtest_records_each_segments_push(broken_daily):
    result = backtest(broken_daily(DROP), EVAL, with_checks=False)
    day = next(r for r in result.rows if r.metric == "sales" and r.week == WED)
    assert day.scan_sizes and max(p for _, p in day.scan_sizes) > 1.0
