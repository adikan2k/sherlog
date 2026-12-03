"""The event calendar: real public events that move the numbers (decision D-044).

The band leaves the weeks an event touches, and the week after, out of its history,
so a strike or a Black Friday does not teach it that big swings are normal.
"""

from datetime import date, timedelta
from pathlib import Path

import yaml
from pydantic import BaseModel

EVENTS_FILE = "events.yaml"


class Event(BaseModel):
    id: str
    name: str
    start: date
    end: date
    source: str
    note: str = ""


def load_events(context_dir: Path) -> list[Event]:
    """The events in context_dir/events.yaml; none when the file is missing."""
    path = context_dir / EVENTS_FILE
    if not path.is_file():
        return []
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    return [Event.model_validate(e) for e in data.get("events", [])]


def monday(d: date) -> date:
    return d - timedelta(days=d.weekday())


def event_days(events: list[Event], buffer_days: int = 7) -> set[date]:
    """Every day of every event, plus buffer_days days after: the daily form of event_weeks
    (D-080)."""
    days: set[date] = set()
    for e in events:
        day = e.start
        while day <= e.end + timedelta(days=buffer_days):
            days.add(day)
            day += timedelta(days=1)
    return days


def event_weeks(events: list[Event], buffer_weeks: int = 1) -> set[date]:
    """The Mondays of every week holding an event day, plus buffer_weeks weeks after."""
    weeks: set[date] = set()
    for e in events:
        first, last = monday(e.start), monday(e.end)
        week = first
        while week <= last + timedelta(weeks=buffer_weeks):
            weeks.add(week)
            week += timedelta(weeks=1)
    return weeks
