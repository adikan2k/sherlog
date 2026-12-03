"""A small world for the replay's tests (D-082): the toy shop as a monthly archive, and the
toy daily config with its sales table read from a landing folder."""

from __future__ import annotations

from pathlib import Path

import duckdb

from agent.config import DatasetConfig, ReplayConfig, TableConfig
from tests import toy

TYPES = "{'sold_at': 'TIMESTAMP', 'amount': 'DOUBLE', 'late': 'BOOLEAN'}"


def write_archive(archive_dir: Path) -> Path:
    """Write the toy rows as one Parquet file per month, as the airline archive is."""
    toy.write_toy_raw(archive_dir / "raw")
    csv = (archive_dir / "raw" / "sales.csv").as_posix()
    with duckdb.connect() as con:
        con.execute(
            f"CREATE VIEW rows AS SELECT * FROM read_csv('{csv}', header = true, types = {TYPES})"
        )
        months = [
            m
            for (m,) in con.execute(
                "SELECT DISTINCT strftime(sold_at, '%Y-%m') FROM rows"
            ).fetchall()
        ]
        for month in months:
            out = (archive_dir / f"{month}.parquet").as_posix()
            con.execute(
                f"COPY (SELECT * FROM rows WHERE strftime(sold_at, '%Y-%m') = '{month}') "
                f"TO '{out}' (FORMAT parquet)"
            )
    return archive_dir


def landing_config(daily: DatasetConfig) -> DatasetConfig:
    """The toy daily config with its sales table a view over the landing folder."""
    table = TableConfig(file="sales/*.parquet", source="landing", primary_key=["sale_id"])
    return daily.model_copy(
        update={
            "tables": {"sales": table},
            "replay": ReplayConfig(table="sales", day_column="sold_at"),
        }
    )
