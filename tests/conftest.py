"""Shared test fixtures. Everything here runs on the toy dataset (tests/toy.py)."""

from pathlib import Path

import pytest

from agent.config import DatasetConfig, load_config
from agent.context import RunContext, open_context
from agent.load import load_dataset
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
    """A read-only run context on the untouched toy database."""
    with open_context(toy_db, toy_config, tmp_path) as ctx:
        yield ctx
