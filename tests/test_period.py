"""The period helper (D-080): what a period is, and which earlier ones it is compared with."""

from datetime import date, timedelta

import pytest
from pydantic import ValidationError

from agent.cli import check_request
from agent.config import DatasetConfig
from agent.period import PERIOD_TEXT, REACH, WEEKLY, Period, check_start
from agent.record import Alert
from evals.build import BuildError, build_case
from evals.recipes import Case, Labels
from tests import toy

DAY = Period("day")


def test_week_periods_are_todays_mondays():
    monday = date(2024, 6, 24)
    assert WEEKLY.start(date(2024, 6, 26)) == monday
    assert WEEKLY.length == timedelta(days=7) and WEEKLY.end(monday) == date(2024, 6, 30)
    assert WEEKLY.step == timedelta(days=7) and WEEKLY.trunc == "week"
    prior = [date(2024, 6, 17), date(2024, 6, 10), date(2024, 6, 3), date(2024, 5, 27)]
    assert WEEKLY.comparable(monday) == prior
    assert WEEKLY.comparable(monday, skip=frozenset(prior)) == prior  # weeks never skip


def test_day_periods():
    wed = date(2024, 6, 26)
    assert DAY.start(wed) == wed and DAY.end(wed) == wed
    assert DAY.length == timedelta(days=1) and DAY.step == timedelta(days=7)
    assert DAY.trunc == "day"
    assert DAY.comparable(wed) == [
        date(2024, 6, 19),
        date(2024, 6, 12),
        date(2024, 6, 5),
        date(2024, 5, 29),
    ]


def test_day_comparable_skips_events_and_reaches_back():
    wed = date(2024, 6, 26)
    skip = frozenset({date(2024, 6, 19), date(2024, 6, 5)})
    assert DAY.comparable(wed, 4, skip) == [
        date(2024, 6, 12),
        date(2024, 5, 29),
        date(2024, 5, 22),
        date(2024, 5, 15),
    ]
    every = frozenset(wed - timedelta(weeks=i) for i in range(1, REACH + 1))
    assert DAY.comparable(wed, 4, every) is None
    assert DAY.comparable(wed, 4, every - {wed - timedelta(weeks=i) for i in (2, 9, 20)}) is None


def test_walk_steps_by_the_period_itself():
    first, last = date(2024, 6, 24), date(2024, 7, 1)
    assert list(WEEKLY.walk(first, last)) == [first, last]
    assert list(DAY.walk(first, last)) == [first + timedelta(days=i) for i in range(8)]


def test_text_has_the_dashboard_suffix_for_both():
    assert WEEKLY.t("dashboard_suffix") == "weekly" and DAY.t("dashboard_suffix") == "daily"
    assert PERIOD_TEXT["week"].keys() == PERIOD_TEXT["day"].keys()


def test_check_start_names_the_monday_for_week_data_only():
    tuesday = date(2024, 6, 25)
    assert check_start("week", date(2024, 6, 24)) is None
    assert check_start("week", tuesday) == (
        "2024-06-25 is a Tuesday; weeks are named by their Monday. "
        "Did you mean the week of 2024-06-24?"
    )
    assert check_start("day", tuesday) is None


def test_a_context_knows_its_period(toy_ctx, toy_daily_ctx):
    assert toy_ctx.period == WEEKLY and toy_daily_ctx.period == DAY


def test_a_daily_dataset_may_start_on_a_tuesday(toy_daily_config):
    data = toy_daily_config.model_dump() | {"data_start": date(2024, 1, 2)}
    assert DatasetConfig.model_validate(data).grain == "day"


def test_a_weekly_dataset_still_must_start_on_a_monday(toy_config):
    assert toy_config.grain == "week"
    with pytest.raises(ValidationError, match="data_start 2024-01-02 must be a Monday"):
        DatasetConfig.model_validate(toy_config.model_dump() | {"data_start": date(2024, 1, 2)})


def check(config_dir, week, db, context):
    return check_request("toy", "sales", week, config_dir=config_dir, db=db, context=context)


def test_a_tuesday_alert_is_refused_where_it_enters_not_in_the_model(
    toy_db, toy_ctx, toy_daily_ctx
):
    tuesday = date(2024, 6, 25)
    assert Alert(metric="sales", week_start=tuesday).week_start == tuesday
    refused = check(toy.TOY_DIR, "2024-06-25", toy_db, toy_ctx.context_dir)
    assert refused == check_start("week", tuesday)
    _, alert, _, _ = check(toy.DAY_DIR, "2024-06-25", toy_db, toy_daily_ctx.context_dir)
    assert alert.week_start == tuesday


def test_the_messages_speak_of_days_for_daily_data(toy_db, toy_daily_ctx):
    def ask(week):
        return check(toy.DAY_DIR, week, toy_db, toy_daily_ctx.context_dir)

    assert ask("June 24") == "--week June 24 is not a date; use YYYY-MM-DD"
    assert ask("2030-01-07") == (
        "day 2030-01-07 is outside the data: days from 2024-01-01 to 2024-07-28 can be investigated"
    )


def test_a_case_file_with_a_tuesday_is_refused_when_it_is_built(toy_config, toy_db, tmp_path):
    case = Case(
        id="toy-bad",
        dataset="toy",
        split="dev",
        template="segment_drop",
        seed="x",
        alert=Alert(metric="sales", week_start=date(2024, 6, 25)),
        params={},
        labels=Labels(cause_type="internal_business_change", owner=[], why="unknown"),
    )
    with pytest.raises(BuildError, match="toy-bad.*Did you mean the week of 2024-06-24"):
        build_case(case, toy_config, None, toy_db, toy.TOY_DIR / "context", tmp_path)
