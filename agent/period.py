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

# The words that differ. The weekly entries are prompt bytes: saved replies and the smoke gate
# depend on them, so they are never edited (tests/test_period_text.py).
PERIOD_TEXT: dict[Grain, dict[str, str]] = {
    "week": {"dashboard_suffix": "weekly"},
    "day": {"dashboard_suffix": "daily"},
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
