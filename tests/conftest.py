"""Shared test fixtures. Everything here runs on the toy dataset (tests/toy.py)."""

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
    with open_context(toy_db, toy_config, context_dir) as ctx:
        yield ctx
