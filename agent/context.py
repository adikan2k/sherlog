"""What a stage is given besides the investigation record.

A stage gets a read-only database connection, the dataset's config, and the
folder holding the company context (owners, change log, pipeline log). It is
never given a case file, so it cannot see the answer to a planted case.
"""

from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

import duckdb

from agent.config import DatasetConfig


@dataclass(frozen=True)
class RunContext:
    con: duckdb.DuckDBPyConnection  # opened read-only: the database itself refuses writes
    config: DatasetConfig
    context_dir: Path


@contextmanager
def open_context(db_path: Path, config: DatasetConfig, context_dir: Path) -> Iterator[RunContext]:
    """Open the database read-only for the length of a `with` block, then close it."""
    con = duckdb.connect(str(db_path), read_only=True)
    try:
        yield RunContext(con=con, config=config, context_dir=context_dir)
    finally:
        con.close()
