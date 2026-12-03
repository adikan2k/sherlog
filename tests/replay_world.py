"""A small world for the replay's tests (D-082): the toy shop as a monthly archive, and the
toy daily config with its sales table read from a landing folder."""

from __future__ import annotations

import shutil
from pathlib import Path

import duckdb
import yaml

from agent.config import DatasetConfig, ReplayConfig, TableConfig
from tests import toy

TYPES = "{'sold_at': 'TIMESTAMP', 'amount': 'DOUBLE', 'late': 'BOOLEAN'}"
LANDING = {"file": "sales/*.parquet", "source": "landing", "primary_key": ["sale_id"]}
REPLAY = {"table": "sales", "day_column": "sold_at"}


def write_archive(archive_dir: Path, drop: str | None = None) -> Path:
    """Write the toy rows as one Parquet file per month, as the airline archive is. Rows
    matching the SQL condition `drop` are left out (a planted change)."""
    toy.write_toy_raw(archive_dir / "raw")
    csv = (archive_dir / "raw" / "sales.csv").as_posix()
    keep = f"WHERE NOT ({drop})" if drop else ""
    with duckdb.connect() as con:
        con.execute(
            f"CREATE VIEW rows AS SELECT * FROM read_csv('{csv}', header = true, types = {TYPES}) "
            f"{keep}"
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


def drop_north(*days) -> str:
    """Seven in ten north sales on these days are missing."""
    listed = ", ".join(f"DATE '{d.isoformat()}'" for d in days)
    return f"region = 'north' AND sale_id % 10 < 7 AND CAST(sold_at AS DATE) IN ({listed})"


def landing_config(daily: DatasetConfig) -> DatasetConfig:
    """The toy daily config with its sales table a view over the landing folder."""
    table = TableConfig(**LANDING)
    return daily.model_copy(update={"tables": {"sales": table}, "replay": ReplayConfig(**REPLAY)})


def write_config(folder: Path) -> Path:
    """A config folder: the toy daily one, with the sales table landed and a replay block."""
    shutil.copytree(toy.DAY_DIR, folder, ignore=shutil.ignore_patterns("context", "dashboards"))
    path = folder / "dataset.yaml"
    cfg = yaml.safe_load(path.read_text(encoding="utf-8"))
    cfg["tables"]["sales"] = {**LANDING, "types": cfg["tables"]["sales"].get("types", {})}
    cfg["replay"] = REPLAY
    path.write_text(yaml.safe_dump(cfg, sort_keys=False), encoding="utf-8")
    return folder
