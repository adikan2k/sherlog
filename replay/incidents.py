"""Incidents and rule A (D-082, spec 5.8; the owner's answer of 2026-12-02).

One open incident per metric. An alert joins the open incident; two quiet days in a row
close it; an alert after that opens a new one. Every day an incident is open the free
statistics run gives the day's picture (cause type and top named segment). The paid
investigation runs on the first day, and again only when the picture differs from the one
at the last paid investigation, at most five times per incident.
"""

from __future__ import annotations

from datetime import date
from typing import Literal

from pydantic import BaseModel

from agent.record import Investigation, Pair

CLOSE_AFTER = 2  # quiet days in a row that close an incident


class Picture(BaseModel):
    """What a day's statistics say: the cause type and the top named segment, if any."""

    cause_type: str | None
    pair: Pair | None

    def text(self) -> str:
        cause = self.cause_type.replace("_", " ") if self.cause_type else "no answer"
        return f"{cause} ({self.pair.dimension} {self.pair.segment})" if self.pair else cause


def picture(inv: Investigation) -> Picture:
    """The answer's cause type and first pair."""
    if inv.answer is None:
        return Picture(cause_type=None, pair=None)
    return Picture(
        cause_type=inv.answer.cause_type, pair=inv.answer.pairs[0] if inv.answer.pairs else None
    )


class Incident(BaseModel):
    id: str
    metric: str
    opened: date
    days: list[date]  # the days it was open: alert days and the quiet days in between
    quiet: int  # quiet days in a row so far
    closed: date | None  # the second quiet day in a row; not one of `days`
    paid: int  # paid investigations so far
    last_picture: Picture | None  # the picture at the last paid investigation
    last_record: str | None  # the last saved record of either kind (a path in the run)
    last_report: str | None = None  # the last paid report's record (final review M3)


def step_incident(
    open_: Incident | None, metric: str, day: date, alerted: bool, next_id: str
) -> Incident | None:
    """The metric's incident after `day`: opened, joined, kept open, closed, or none."""
    if open_ is None or open_.closed is not None:
        if not alerted:
            return None
        return Incident(
            id=next_id,
            metric=metric,
            opened=day,
            days=[day],
            quiet=0,
            closed=None,
            paid=0,
            last_picture=None,
            last_record=None,
        )
    if alerted:
        return open_.model_copy(update={"days": [*open_.days, day], "quiet": 0})
    quiet = open_.quiet + 1
    if quiet >= CLOSE_AFTER:
        return open_.model_copy(update={"quiet": quiet, "closed": day})
    return open_.model_copy(update={"days": [*open_.days, day], "quiet": quiet})


def decide(
    incident: Incident, now: Picture, model_on: bool, usd_left: float, cap: int = 5
) -> tuple[Literal["investigation", "statistics"], str]:
    """Rule A: whether today gets a paid investigation, and why (saved with the day)."""
    if not model_on:
        return "statistics", "model off"
    if incident.paid == 0:
        reason = "first day"
    elif now != incident.last_picture:
        then = incident.last_picture.text() if incident.last_picture else "no answer"
        reason = f"the picture changed: {then} → {now.text()}"
    else:
        return "statistics", "same picture as the last investigation"
    if incident.paid >= cap:
        return "statistics", f"cap of {cap} reached"
    if usd_left <= 0:
        return "statistics", "money limit reached"
    return "investigation", reason
