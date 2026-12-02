"""Shared test fixtures. Everything here runs on the toy dataset (tests/toy.py)."""

import shutil
from contextlib import ExitStack
from pathlib import Path

import duckdb
import pytest

from agent.config import DatasetConfig, load_config
from agent.context import RunContext, open_context
from agent.load import load_dataset
from evals.simulate import build_context
from tests import toy


@pytest.fixture(scope="session")
def toy_config() -> DatasetConfig:
    return load_config(toy.TOY_DIR)


@pytest.fixture(scope="session")
def toy_db(toy_config, tmp_path_factory) -> Path:
    """The toy database, loaded once per test run. Tests must not write to it; copy it first."""
    root = tmp_path_factory.mktemp("toy")
    toy.write_toy_raw(root / "raw")
    db_path = root / "base.duckdb"
    load_dataset(toy_config, root / "raw", db_path)
    return db_path


@pytest.fixture
def toy_ctx(toy_db, toy_config, tmp_path) -> RunContext:
    """A read-only run context on the untouched toy database, with its simulated context."""
    context_dir = tmp_path / "context"
    with duckdb.connect(str(toy_db), read_only=True) as con:
        build_context(con, toy_config, toy.TOY_DIR / "context", context_dir, seed=1)
    with open_context(toy_db, toy_config, context_dir, toy.TOY_DIR / "dashboards") as ctx:
        yield ctx


@pytest.fixture(scope="session")
def toy_daily_config() -> DatasetConfig:
    """The toy shop at daily grain (D-080): the same raw rows, so the same database."""
    return load_config(toy.DAY_DIR)


@pytest.fixture
def toy_daily_ctx(toy_db, toy_daily_config, tmp_path) -> RunContext:
    """A read-only run context on the untouched toy database, at daily grain."""
    context_dir = tmp_path / "context_daily"
    with duckdb.connect(str(toy_db), read_only=True) as con:
        build_context(con, toy_daily_config, toy.DAY_DIR / "context", context_dir, seed=1)
    with open_context(toy_db, toy_daily_config, context_dir, toy.DAY_DIR / "dashboards") as ctx:
        yield ctx


@pytest.fixture
def broken_daily(toy_db, toy_daily_config, tmp_path):
    """`broken`, at daily grain."""
    yield from _broken(toy_db, toy_daily_config, toy.DAY_DIR, tmp_path)


@pytest.fixture
def broken(toy_db, toy_config, tmp_path):
    """Make a changed copy of the toy database and return a read-only run context on it.

    broken(sql, params=(), pipeline_edits=()) copies the toy database, runs sql on a
    writable connection, rebuilds the simulated context from the changed copy (with any
    pipeline log edits), and opens it read-only. It can be called more than once per test.
    """
    yield from _broken(toy_db, toy_config, toy.TOY_DIR, tmp_path)


def _broken(toy_db, config, toy_dir, tmp_path):
    stack = ExitStack()
    count = 0

    def make(sql: str, params=(), pipeline_edits=()) -> RunContext:
        nonlocal count
        count += 1
        folder = tmp_path / f"broken{count}"
        folder.mkdir()
        db_path = folder / "case.duckdb"
        shutil.copy(toy_db, db_path)
        with duckdb.connect(str(db_path)) as con:
            con.execute(sql, list(params))
            build_context(
                con,
                config,
                toy_dir / "context",
                folder / "context",
                seed=1,
                pipeline_edits=pipeline_edits,
            )
        return stack.enter_context(
            open_context(db_path, config, folder / "context", toy_dir / "dashboards")
        )

    with stack:
        yield make
