"""The replay's saved state (D-082, spec 5.4): last loaded day, incidents, money spent.
Saved through a temporary file and a rename, so a stop part-way leaves the last good state."""

from __future__ import annotations

import os
from datetime import date, timedelta
from pathlib import Path

from pydantic import BaseModel

from replay.incidents import Incident


class ReplayState(BaseModel):
    run_id: str
    start: date
    end: date
    last_day: date | None  # the last day fully done; None before the first
    incidents: list[Incident]
    next_incident: int  # the number the next incident id gets
    usd: float  # money spent so far in this run
    settings: dict

    def save(self, path: Path) -> None:
        tmp = path.with_name(path.name + ".tmp")
        tmp.write_text(self.model_dump_json(indent=2), encoding="utf-8")
        os.replace(tmp, path)

    @classmethod
    def load(cls, path: Path) -> ReplayState:
        return cls.model_validate_json(path.read_text(encoding="utf-8"))

    def next_day(self) -> date | None:
        """The day to do next, or None when the replay is over."""
        day = self.start if self.last_day is None else self.last_day + timedelta(days=1)
        return day if day <= self.end else None
