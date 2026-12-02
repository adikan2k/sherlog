from datetime import date

from evals.backtest import backtest
from evals.recipes import EvalConfig, ExcludedWindow, Period, load_eval_config
from tests import toy

EVAL = load_eval_config(toy.TOY_DIR / "eval.yaml")
PERIODS = [
    Period(name="first half", start=date(2024, 1, 1), end=date(2024, 5, 31)),
    Period(name="second half", start=date(2024, 6, 1), end=date(2024, 7, 28)),
]


def with_(**changes) -> EvalConfig:
    return EVAL.model_copy(update=changes)


def test_clean_toy_has_no_flags(toy_ctx):
    result = backtest(toy_ctx, EVAL)
    # the two counts are steady; the toy's late share is a fixed pattern and may wobble once
    judged = [
        r for r in result.rows if r.status != "too_little_history" and r.metric != "late_share"
    ]
    assert judged and not [r for r in judged if r.flagged]
    assert {r.metric for r in result.rows} == {"sales", "takings", "late_share"}


def test_early_weeks_are_not_judged(toy_ctx):
    rows = [r for r in backtest(toy_ctx, EVAL).rows if r.metric == "sales"]
    assert rows[0].week == toy.TOY_START and rows[0].status == "too_little_history"
    assert len(rows) == 30


def test_planted_week_is_flagged(broken):
    rows = backtest(broken(toy.DROP_NORTH_70), EVAL).rows
    flagged = {(r.metric, r.week) for r in rows if r.flagged}
    assert ("sales", toy.WEEK25) in flagged


def test_a_failed_check_flags_a_week(broken):
    ctx = broken("DELETE FROM sales WHERE CAST(sold_at AS DATE) = ?", [toy.WED])
    row = next(r for r in backtest(ctx, EVAL).rows if (r.metric, r.week) == ("sales", toy.WEEK25))
    assert row.flagged and row.failed_checks == ["completeness"]


def test_excluded_week_is_listed_not_counted(broken):
    window = ExcludedWindow(start=toy.WEEK25, end=date(2024, 6, 30), reason="test event")
    result = backtest(broken(toy.DROP_NORTH_70), with_(exclude_weeks=[window]))
    row = next(r for r in result.rows if (r.metric, r.week) == ("sales", toy.WEEK25))
    assert row.excluded_reason == "test event"
    summary = result.summary()
    assert "test event" in summary
    # weeks 16-29 are judgeable (each needs 4 baseline weeks and 12 of history); one is excluded
    assert "| sales | all | 13 | 0 | 0.0% |" in summary


def test_summary_splits_by_period(toy_ctx):
    summary = backtest(toy_ctx, with_(periods=PERIODS)).summary()
    assert "| sales | first half |" in summary and "| sales | second half |" in summary


def test_backtest_uses_the_calendar(toy_db, toy_config, toy_ctx):
    import yaml

    from agent.context import open_context

    (toy_ctx.context_dir / "events.yaml").write_text(
        yaml.safe_dump(
            {
                "events": [
                    {
                        "id": "x",
                        "name": "X",
                        "start": "2024-04-03",
                        "end": "2024-04-03",
                        "source": "s",
                    }
                ]
            }
        ),
        encoding="utf-8",
    )
    with open_context(toy_db, toy_config, toy_ctx.context_dir) as ctx:
        rows = backtest(ctx, EVAL).rows
    assert any(r.band_excluded > 0 for r in rows)


def row(metric, week_i, period, max_contrib):
    from evals.backtest import BacktestRow

    return BacktestRow(
        metric=metric,
        week=date(2024, 1, 1),
        status="no_real_change",
        failed_checks=[],
        period=period,
        excluded_reason=None,
        max_contrib=max_contrib,
    )


def test_contribution_k_is_the_smallest_within_budget_in_every_period():
    from evals.backtest import BacktestResult, choose_k_contrib

    rows = [row("m", i, "p1", d) for i, d in enumerate([1, 1, 1, 1, 1, 1, 1, 1, 1, 3.2])]
    rows += [row("m", i, "p2", d) for i, d in enumerate([1, 1, 1, 1, 1, 1, 1, 1, 4.6, 5.1])]
    k, table = choose_k_contrib(BacktestResult(rows=rows), grid=[2.0, 3.0, 4.0, 5.0, 6.0])
    # p1: 10% at 3.0; p2: 20% at 4.0, 10% at 5.0 -> the smallest k within 10% in both is 5.0
    assert k == {"m": 5.0} and "| m | p2 | 10 |" in table


def test_contribution_test_off_when_no_k_fits():
    from evals.backtest import BacktestResult, choose_k_contrib

    rows = [row("m", i, "p", 99.0) for i in range(5)]
    assert choose_k_contrib(BacktestResult(rows=rows), grid=[2.0, 8.0])[0] == {"m": None}


def test_backtest_records_contribution_distances(broken):
    rows = backtest(broken(toy.DROP_NORTH_70), EVAL).rows
    r = next(r for r in rows if (r.metric, r.week) == ("sales", toy.WEEK25))
    assert r.max_contrib is not None and r.max_contrib > 3


def test_backtest_records_the_top_share_distance(broken):
    # D-057: the largest share-move distance among the 3 biggest share moves
    rows = backtest(broken(toy.DROP_NORTH_70), EVAL).rows
    r = next(r for r in rows if (r.metric, r.week) == ("sales", toy.WEEK25))
    assert r.max_share is not None and r.max_share > 3


def test_share_k_is_chosen_like_contrib_k():
    from evals.backtest import BacktestResult, choose_k

    rows = [
        row("m", i, "p", 1.0).model_copy(update={"max_share": d})
        for i, d in enumerate([1, 1, 1, 1, 1, 1, 1, 1, 1, 4.6])
    ]
    k, _ = choose_k(BacktestResult(rows=rows), "max_share", grid=[2.0, 4.0, 5.0])
    assert k == {"m": 2.0}  # 10% at 2.0 is within budget
    rows[0] = rows[0].model_copy(update={"max_share": 4.5})
    assert choose_k(BacktestResult(rows=rows), "max_share", grid=[2.0, 4.0, 5.0])[0] == {"m": 5.0}


def test_claim_k_counts_only_weeks_with_a_named_segment():  # D-064
    from evals.backtest import BacktestResult, choose_k

    rows = [row("m", i, "p", 1.0).model_copy(update={"max_claim": None}) for i in range(10)]
    rows[0] = rows[0].model_copy(update={"max_claim": 4.5})
    rows[1] = rows[1].model_copy(update={"max_claim": 1.0})
    # over all 10 weeks, 4.5 is 10% (k=2 fits); over the 2 weeks with an entry it is 50%
    assert choose_k(BacktestResult(rows=rows), "max_claim", grid=[2.0, 5.0])[0] == {"m": 2.0}
    got = choose_k(BacktestResult(rows=rows), "max_claim", grid=[2.0, 5.0], among_present=True)
    assert got[0] == {"m": 5.0}


def test_backtest_records_the_claim_statistic_of_named_segments(broken):  # D-064
    from datetime import timedelta

    from agent.record import Pair

    named = [
        (toy.WEEK25 - timedelta(days=3), "a survey", Pair(dimension="region", segment="north"))
    ]
    rows = backtest(broken(toy.DROP_NORTH_70), EVAL, business=named).rows
    at = {(r.metric, r.week): r for r in rows}
    assert at[("sales", toy.WEEK25)].max_claim > 3  # the planted drop, named
    assert at[("sales", toy.WEEK25 - timedelta(weeks=4))].max_claim is None  # no entry near


def test_the_claim_backtest_counts_what_b1plus_links_too(broken):  # review I2
    from datetime import timedelta

    from agent.record import Pair

    # the entry was written about south (which did not move), but its text names north,
    # so B1+'s rule tests north too: the calibration must see that
    named = [
        (
            toy.WEEK25 - timedelta(days=3),
            "Paused ads up north",
            Pair(dimension="region", segment="south"),
        )
    ]
    rows = backtest(broken(toy.DROP_NORTH_70), EVAL, business=named).rows
    at = {(r.metric, r.week): r for r in rows}
    assert at[("sales", toy.WEEK25)].max_claim > 3


# D-071: the lead test's bar, counted per segment-week


def test_lead_k_is_chosen_per_segment_week():
    from evals.backtest import BacktestResult, choose_k

    rows = [
        row("m", i, "p", 1.0).model_copy(update={"lead_stat": 0.0, "segment": f"d=s{i}"})
        for i in range(10)
    ]
    rows[0] = rows[0].model_copy(update={"lead_stat": 4.5})
    assert choose_k(BacktestResult(rows=rows), "lead_stat", grid=[2.0, 5.0])[0] == {"m": 2.0}


def lead_rows(ctx, segment):
    from evals.backtest import lead_backtest

    return [
        r
        for r in lead_backtest(ctx, EVAL).rows
        if r.metric == "sales" and r.week == toy.WEEK25 and r.segment == segment
    ]


def test_lead_backtest_scores_a_moved_segment_that_closes_the_gap(broken):
    north = lead_rows(broken(toy.DROP_NORTH_70), "region=north")
    assert len(north) == 1 and north[0].lead_stat > 3


def test_lead_backtest_gives_zero_to_a_segment_that_does_not_close_the_gap(broken):
    (south,) = lead_rows(broken(toy.DROP_NORTH_70), "region=south")
    assert south.lead_stat == 0.0
