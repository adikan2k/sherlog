from evals.events import check_events
from evals.recipes import EventCheck, Figure, load_eval_config
from tests import toy

EVAL = load_eval_config(toy.TOY_DIR / "eval.yaml")


def event(*figures):
    return EventCheck(
        name="test event",
        alert={"metric": "sales", "week_start": toy.WEEK25},
        figures=list(figures),
    )


def check(ctx, *figures):
    return check_events(ctx, EVAL.model_copy(update={"events": [event(*figures)]}))[0]


def test_figure_within_ten_percent_is_reproduced(toy_ctx):
    result = check(toy_ctx, Figure(label="f", sql="SELECT 105", quoted=100, unit="count"))
    assert result.figures[0].ours == 105 and result.figures[0].reproduced


def test_figure_outside_is_not(toy_ctx):
    result = check(toy_ctx, Figure(label="f", sql="SELECT 120", quoted=100, unit="count"))
    assert not result.figures[0].reproduced


def test_negative_figures_compare_by_size(toy_ctx):
    result = check(toy_ctx, Figure(label="f", sql="SELECT -0.36", quoted=-0.38, unit="relative"))
    assert result.figures[0].reproduced


def test_event_reports_the_band_verdict(broken):
    result = check(
        broken(toy.DROP_NORTH_70), Figure(label="f", sql="SELECT 1", quoted=1, unit="count")
    )
    assert result.status == "moved" and result.change < result.low


def test_figure_sql_runs_against_the_data(toy_ctx):
    sql = "SELECT COUNT(*) FROM sale_facts WHERE sold_on = DATE '2024-01-01'"
    assert check(toy_ctx, Figure(label="f", sql=sql, quoted=21, unit="count")).figures[0].ours == 21
