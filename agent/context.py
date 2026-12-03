"""What a stage is given besides the investigation record.

A stage gets a read-only database connection, the dataset's config, and the
folder holding the company context (owners, change log, pipeline log). It is
never given a case file, so it cannot see the answer to a planted case.
"""

from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

import duckdb

from agent.calendar import Event, event_days, event_weeks, load_events
from agent.config import DatasetConfig
from agent.period import Period


@dataclass(frozen=True)
class RunContext:
    con: duckdb.DuckDBPyConnection  # opened read-only: the database itself refuses writes
    config: DatasetConfig
    context_dir: Path
    dashboards_dir: Path | None = None  # the dashboard queries this world's BI tool runs
    events: list[Event] = field(default_factory=list)  # real calendar events (D-044)

    @property
    def period(self) -> Period:
        """What one period of this dataset is: a week or a day (D-080)."""
        return Period(self.config.grain)

    @property
    def index_path(self) -> Path:
        """The world's document index, written when its context was built (D-056)."""
        return self.context_dir / "docs.sqlite"

    @property
    def skip_weeks(self) -> frozenset[date]:
        """Weeks the bands leave out of their history: event weeks and the week after. For
        daily data, event days and the seven after, left out of a day's baseline too (D-080)."""
        days = event_days if self.config.grain == "day" else event_weeks
        return frozenset(days(self.events))


@contextmanager
def open_context(
    db_path: Path,
    config: DatasetConfig,
    context_dir: Path,
    dashboards_dir: Path | None = None,
    as_of: date | None = None,
) -> Iterator[RunContext]:
    """Open the database read-only for the length of a `with` block, then close it. With
    `as_of`, only calendar entries public by that day are loaded (D-082)."""
    con = duckdb.connect(str(db_path), read_only=True)
    try:
        yield RunContext(
            con=con,
            config=config,
            context_dir=context_dir,
            dashboards_dir=dashboards_dir,
            events=load_events(context_dir, as_of),
        )
    finally:
        con.close()
