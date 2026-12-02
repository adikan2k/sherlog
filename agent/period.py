"""What a period is: a week or a day, as the dataset says (decision D-080).

Every stage compares a period with earlier ones. A week is compared with the weeks before
it; a day with the same weekday in earlier weeks. Either way the step back is seven days.
What differs is how long a period is, how it is bucketed in SQL, which earlier periods are
"normal", and the words used. All four are answered here, so no stage assumes a Monday.
"""

from collections.abc import Iterator
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Literal

from agent.stats import BASELINE_WEEKS, HISTORY_MAX

Grain = Literal["week", "day"]

REACH = 20  # how many same weekdays back a day may look for periods with no event in them

# The words that differ. The weekly entries are prompt bytes or report text: saved replies and
# the smoke gate depend on them, so they are never edited (tests/test_period_text.py). Field
# and tool names stay the same at both grains; only their descriptions differ (D-080).
PERIOD_TEXT: dict[Grain, dict[str, str]] = {
    "week": {
        "dashboard_suffix": "weekly",
        "alert_head": "for the week of {start}",
        "events_now": "Calendar events in this week: ",
        "against_median": "against a 4-week median of",
        "past": "past weeks",
        "whole": "the week",
        "gap_now": "this week",
        "after_alert": "or after the alert week",
        "no_rows": "in the baseline weeks",
        "row_belongs": "A row belongs to the week of its {column}.",
        "band_note": "calendar exclusion left too few weeks; band uses all weeks",
        "b0_table": "Weekly {metric}, total",
        "b0_change": "change vs 4-week median",
        "tool_segment_history": "one segment's weekly values and its own band verdict",
        "tool_compare_weeks": "one segment's value in chosen weeks",
        "tool_timing": "daily values in the alert week against the usual day, and the first day the metric fell below 80% of usual",
        "tool_dashboard_series": "the dashboard's weekly numbers",
        "tool_changelog": "change-log entries near the alert week (simulated log)",
        "tool_search_docs": "search the documents (metric definitions by version, table notes, calendar events, past incidents) for the alert week; stale ones are flagged",
        "series": "weekly",
        "alert": "alert week",
        "chosen": "chosen weeks",
        "daily_values": "daily values in the alert week",
        "level": "at their 4-week level",
        "pooled": "four baseline weeks pooled against the alert week",
        "usual": "usual (mean of {n} weeks) against the alert week",
        "runs_of": "week of {start}",
        "report_when": "Week: {start} to {end}",
        "report_now": "This week",
        "report_median": "median of the 4 weeks before",
        "report_usable": "{n} usable weeks, 12 needed",
        "report_from": "from {n} weeks",
        "report_shares": "the four baseline weeks taken together",
        "answer_when": "for the week of {start}",
        "answer_baseline": "its 4-week baseline",
    },
    "day": {
        "dashboard_suffix": "daily",
        "alert_head": "for the day {start}, compared with earlier days of the same weekday",
        "events_now": "Calendar events on this day: ",
        "against_median": "against a median over 4 earlier days of the same weekday of",
        "past": "past days of the same weekday",
        "whole": "the day",
        "gap_now": "this day",
        "after_alert": "or after the alert day",
        "no_rows": "on the baseline days",
        "row_belongs": "A row belongs to the day of its {column}.",
        "band_note": "calendar exclusion left too few days; band uses all days",
        "b0_table": "Daily {metric} on this weekday, total",
        "b0_change": "change vs median of 4 days",
        "tool_segment_history": "one segment's values on this weekday and its own band verdict ('weeks' holds days, each the same weekday as the alert)",
        "tool_compare_weeks": "one segment's value on chosen days ('weeks' takes dates on the alert's own weekday)",
        "tool_timing": "values on the alert day and the six days before it, each against its usual for that weekday, and the first day the metric fell below 80% of usual",
        "tool_dashboard_series": "the dashboard's numbers on this weekday",
        "tool_changelog": "change-log entries near the alert day (simulated log)",
        "tool_search_docs": "search the documents (metric definitions by version, table notes, calendar events, past incidents) for the alert day; stale ones are flagged",
        "series": "daily",
        "alert": "alert day",
        "chosen": "chosen days",
        "daily_values": "daily values up to the alert day",
        "level": "at their usual level for this weekday",
        "pooled": "four baseline days pooled against the alert day",
        "usual": "usual (mean of {n} days) against the alert day",
        "runs_of": "{start}",
        "report_when": "Day: {start}",
        "report_now": "This day",
        "report_median": "median of 4 earlier days of the same weekday",
        "report_usable": "{n} usable days, 12 needed",
        "report_from": "from {n} days",
        "report_shares": "the four baseline days taken together",
        "answer_when": "for {start}",
        "answer_baseline": "its baseline (4 earlier days of the same weekday)",
    },
}


@dataclass(frozen=True)
class Period:
    grain: Grain

    @property
    def length(self) -> timedelta:
        return timedelta(days=7 if self.grain == "week" else 1)

    @property
    def step(self) -> timedelta:
        """From a period to the one it is compared with, at either grain."""
        return timedelta(days=7)

    @property
    def trunc(self) -> str:
        """The unit for SQL's date_trunc."""
        return self.grain

    def start(self, d: date) -> date:
        """The first day of the period holding d: its Monday, or d itself."""
        return d - timedelta(days=d.weekday()) if self.grain == "week" else d

    def end(self, p: date) -> date:
        """The last day of the period that starts on p."""
        return p + self.length - timedelta(days=1)

    def comparable(
        self, p: date, n: int = BASELINE_WEEKS, skip: frozenset[date] = frozenset()
    ) -> list[date] | None:
        """The n earlier periods p's normal is taken from, nearest first.

        A week's are the n weeks before it, whatever `skip` holds (the weekly baseline has
        never left a week out). A day's are the n nearest same weekdays not in `skip`, at most
        REACH back; None when there are fewer, which is too little history."""
        if self.grain == "week":
            return [p - self.step * i for i in range(1, n + 1)]
        found = [d for i in range(1, REACH + 1) if (d := p - self.step * i) not in skip]
        return found[:n] if len(found) >= n else None

    @property
    def history(self) -> timedelta:
        """How far back a series must reach so that every period of a band's history has its
        own baseline."""
        return self.step * (HISTORY_MAX + (BASELINE_WEEKS if self.grain == "week" else REACH))

    def walk(self, first: date, last: date) -> Iterator[date]:
        """Every period start from first to last, both included."""
        p = first
        while p <= last:
            yield p
            p += self.length

    def t(self, key: str, **values) -> str:
        return PERIOD_TEXT[self.grain][key].format(**values)


WEEKLY = Period("week")


def check_start(grain: Grain, d: date) -> str | None:
    """Why d cannot name a period, or None. Week data is named by its Mondays."""
    if grain == "week" and d.weekday() != 0:
        return (
            f"{d} is a {d:%A}; weeks are named by their Monday. "
            f"Did you mean the week of {WEEKLY.start(d)}?"
        )
    return None
