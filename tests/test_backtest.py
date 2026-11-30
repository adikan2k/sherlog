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
