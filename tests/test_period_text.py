"""The words (D-080, plan task 6): weekly text is what it was before daily grain, byte for byte;
daily text speaks of days."""

import os
import re
import string

from agent.period import PERIOD_TEXT
from tests.toy import DROP_NORTH_70
from tests.weekly_text import DROP_NORTH_DAY, GOLDEN, daily_text, weekly_text


def test_a_weekly_run_says_exactly_what_it_said_before(broken):
    now = weekly_text(broken(DROP_NORTH_70))
    if os.environ.get("SHERLOG_RECORD_WEEKLY_TEXT") == "1":
        GOLDEN.write_text(now, encoding="utf-8", newline="\n")
    before = GOLDEN.read_text(encoding="utf-8")
    for a, b in zip(before.splitlines(), now.splitlines(), strict=False):
        assert a == b
    assert now == before


def test_both_grains_have_the_same_keys_and_placeholders():
    def fields(text):
        return {f for _, f, _, _ in string.Formatter().parse(text) if f}

    week, day = PERIOD_TEXT["week"], PERIOD_TEXT["day"]
    assert week.keys() == day.keys()
    # a daily phrase may use fewer values (a day has no separate end), never others
    assert all(fields(day[k]) <= fields(week[k]) for k in week)


# the names kept at both grains (spec 5.7), and words that are not about a week-long period
KEPT = re.compile(
    r"compare_weeks|excluded_weeks|week_start|\"weeks\"|'weeks'|weekdays?|\"Weeks\"|whole-week"
)


def test_a_daily_run_never_says_week(broken_daily):
    text = daily_text(broken_daily(DROP_NORTH_DAY))
    stray = [line for line in text.splitlines() if "week" in KEPT.sub("", line).lower()]
    assert stray == []


def test_a_daily_run_names_the_day_and_how_it_is_compared(broken_daily):
    text = daily_text(broken_daily(DROP_NORTH_DAY))
    assert "for the day 2024-06-26, compared with earlier days of the same weekday" in text
    assert "sales_daily" in text and "Day: 2024-06-26 " in text
    assert "Sherlog: sales for 2024-06-26 changed" in text
