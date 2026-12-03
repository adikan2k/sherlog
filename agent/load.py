"""Builds a dataset's DuckDB database from its raw CSV files (decision D-016).

This is one of only two places that open a writable database. It builds into a
temporary file and swaps it in at the end, so a failed load never damages a
database that was already there.
"""

import hashlib
import os
from pathlib import Path

import duckdb
from pydantic import BaseModel

from agent.config import DatasetConfig


class LoadError(ValueError):
    """The raw files are not what the config says they should be."""


class LoadReport(BaseModel):
    rows: dict[str, int]  # table -> rows loaded
    fingerprint: str  # changes whenever any raw file changes


def _quote(text: str) -> str:
    """A SQL string literal. Paths and types come from our own config, not from users."""
    return "'" + text.replace("'", "''") + "'"


def _fingerprint(config: DatasetConfig, raw_dir: Path) -> str:
    """SHA-256 over every raw file's bytes, in table-name order. A landing table's files
    arrive later, so its config stands in for them (D-082)."""
    digest = hashlib.sha256()
    for name in sorted(config.tables):
        digest.update(name.encode())
        if config.tables[name].source == "landing":
            digest.update(config.tables[name].model_dump_json().encode())
            continue
        with open(raw_dir / config.tables[name].file, "rb") as f:
            while chunk := f.read(1 << 20):
                digest.update(chunk)
    return digest.hexdigest()


def _build(con: duckdb.DuckDBPyConnection, config: DatasetConfig, raw_dir: Path) -> dict[str, int]:
    rows = {}
    for name, table in config.tables.items():
        if table.source == "landing":
            rows[name] = _landing_view(con, name, table.file, raw_dir)
            continue
        types = ", ".join(f"{_quote(col)}: {_quote(kind)}" for col, kind in table.types.items())
        options = "header = true" + (f", types = {{{types}}}" if types else "")
        path = _quote(str(raw_dir / table.file))
        try:
            con.execute(f'CREATE TABLE "{name}" AS SELECT * FROM read_csv({path}, {options})')
        except duckdb.Error as error:
            reason = str(error).splitlines()[0]  # DuckDB's full message runs to many lines
            raise LoadError(f"{table.file}: could not be read as CSV: {reason}") from error
        count = con.execute(f'SELECT COUNT(*) FROM "{name}"').fetchone()[0]
        if table.expected_rows is not None and count != table.expected_rows:
            raise LoadError(f"{table.file}: expected {table.expected_rows} rows, found {count}")
        if table.primary_key:
            key = ", ".join(f'"{col}"' for col in table.primary_key)
            repeated = con.execute(
                f'SELECT COUNT(*) FROM (SELECT 1 FROM "{name}" GROUP BY {key} HAVING COUNT(*) > 1)'
            ).fetchone()[0]
            if repeated:
                raise LoadError(
                    f"{table.file}: primary key ({', '.join(table.primary_key)}) is not unique: "
                    f"{repeated} value(s) appear more than once"
                )
        rows[name] = count
    for name, select in config.views.items():
        con.execute(f'CREATE VIEW "{name}" AS {select}')
    return rows


def _landing_view(con: duckdb.DuckDBPyConnection, name: str, pattern: str, folder: Path) -> int:
    """A view over a landing folder's Parquet files (D-082). DuckDB lists the files again on
    every query, so a day landed later is seen without touching this database."""
    glob = _quote((folder.resolve() / pattern).as_posix())
    try:
        con.execute(f'CREATE VIEW "{name}" AS SELECT * FROM read_parquet({glob})')
        return con.execute(f'SELECT COUNT(*) FROM "{name}"').fetchone()[0]
    except duckdb.Error as error:
        if not list(folder.glob(pattern)):
            raise LoadError(f"{pattern}: no files found in {folder}") from error
        reason = str(error).splitlines()[0]
        raise LoadError(f"{pattern}: could not be read as Parquet: {reason}") from error


def load_dataset(config: DatasetConfig, raw_dir: Path, db_path: Path) -> LoadReport:
    """Load every configured raw file into a fresh database at db_path. For a landing table,
    raw_dir is the landing folder and the table is a view over it."""
    missing = [
        t.file
        for t in config.tables.values()
        if t.source == "csv" and not (raw_dir / t.file).is_file()
    ]
    if missing:
        raise LoadError(f"missing raw file(s) in {raw_dir}: {', '.join(missing)}")

    fingerprint = _fingerprint(config, raw_dir)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = db_path.with_name(db_path.name + ".tmp")
    tmp_path.unlink(missing_ok=True)
    try:
        with duckdb.connect(str(tmp_path)) as con:
            rows = _build(con, config, raw_dir)
            con.execute("CREATE TABLE _meta (key VARCHAR, value VARCHAR)")
            con.execute("INSERT INTO _meta VALUES ('fingerprint', ?)", [fingerprint])
        os.replace(tmp_path, db_path)  # the old database is replaced only on success
    finally:
        for leftover in (tmp_path, tmp_path.with_name(tmp_path.name + ".wal")):
            leftover.unlink(missing_ok=True)
    return LoadReport(rows=rows, fingerprint=fingerprint)
