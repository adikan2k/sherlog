"""Where Sherlog's files live.

Code and config sit in the repository. Heavy, fast-changing files (DuckDB
databases, built cases, saved runs) sit in a data folder that can be moved
outside the repository with the SHERLOG_DATA_DIR environment variable.
"""

import os
from pathlib import Path


def repo_root() -> Path:
    """The repository folder: the parent of this file's `agent/` folder."""
    return Path(__file__).resolve().parent.parent


def data_dir() -> Path:
    """The data folder: SHERLOG_DATA_DIR if set, otherwise `<repo>/data`."""
    override = os.environ.get("SHERLOG_DATA_DIR")
    return Path(override) if override else repo_root() / "data"


def base_db(dataset: str) -> Path:
    """The untouched database for a dataset, as built by the loader."""
    return data_dir() / dataset / "base.duckdb"


def dataset_dir(dataset: str) -> Path:
    """The folder holding a dataset's dataset.yaml and metrics.yaml."""
    return repo_root() / "semantic" / dataset


def dashboards_dir(dataset: str) -> Path:
    """The folder holding a dataset's (simulated) dashboard queries."""
    return repo_root() / "dashboards" / dataset


def context_src_dir(dataset: str) -> Path:
    """The folder holding a dataset's committed (simulated) company context."""
    return repo_root() / "context" / dataset
