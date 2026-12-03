"""The airline replay's archive (D-082, brief step A): thirteen months of the US Bureau of
Transportation Statistics' "Reporting Carrier On-Time Performance" table, January 2022 to
January 2023, downloaded into the data folder if missing (raw files are never committed) and
written as one Parquet file per month under data/archive/airline/.

    uv run python -m scripts.airline_download

The archive keeps only the columns the dataset config uses, typed, plus `flight_id`: the month
and the row's position in that month's file, because the table has no key of its own and the
duplicates check needs one. Nothing Sherlog reads points at the archive; the replay copies
one day at a time from it into a landing folder.
"""

from __future__ import annotations

import urllib.request
import zipfile
from pathlib import Path

import duckdb

from agent.paths import data_dir

MONTHS = [f"2022_{m}" for m in range(1, 13)] + ["2023_1"]
URL = (
    "https://transtats.bts.gov/PREZIP/"
    "On_Time_Reporting_Carrier_On_Time_Performance_1987_present_{month}.zip"
)
RAW = data_dir() / "raw" / "airline"
ARCHIVE = data_dir() / "archive" / "airline"

# The table's own field names (readme.html in each zip), cast to what the config expects.
COLUMNS = """
    CAST(FlightDate AS DATE) AS FlightDate,
    Reporting_Airline,
    OriginState,
    CAST(CRSDepTime AS INTEGER) AS CRSDepTime,
    CAST(DistanceGroup AS INTEGER) AS DistanceGroup,
    CAST(CAST(Cancelled AS DOUBLE) AS INTEGER) AS Cancelled,
    CAST(CAST(Diverted AS DOUBLE) AS INTEGER) AS Diverted,
    CAST(CAST(ArrDel15 AS DOUBLE) AS INTEGER) AS ArrDel15
"""


def raw_csv(month: str) -> Path:
    """The month's CSV, downloaded and unzipped into RAW if missing."""
    RAW.mkdir(parents=True, exist_ok=True)
    archive = RAW / f"ontime_{month}.zip"
    if not archive.is_file():
        print(f"downloading {URL.format(month=month)}")
        urllib.request.urlretrieve(URL.format(month=month), archive)
    with zipfile.ZipFile(archive) as z:
        name = next(n for n in z.namelist() if n.endswith(".csv"))
        target = RAW / name
        if not target.is_file():
            z.extract(name, RAW)
    return target


def write_month(con: duckdb.DuckDBPyConnection, month: str) -> int:
    """Write the month's archive file (through a temporary name) and return its rows."""
    year, number = month.split("_")
    tag = f"{year}{int(number):02d}"
    out = ARCHIVE / f"{year}-{int(number):02d}.parquet"
    if out.is_file():
        return con.execute(f"SELECT COUNT(*) FROM '{out.as_posix()}'").fetchone()[0]
    tmp = out.with_suffix(".tmp")
    csv = raw_csv(month).as_posix()
    con.execute(
        f"""COPY (
            SELECT '{tag}-' || row_number() OVER () AS flight_id, {COLUMNS}
            FROM read_csv('{csv}', header = true, all_varchar = true)
        ) TO '{tmp.as_posix()}' (FORMAT parquet)"""
    )
    tmp.replace(out)
    return con.execute(f"SELECT COUNT(*) FROM '{out.as_posix()}'").fetchone()[0]


def main() -> None:
    ARCHIVE.mkdir(parents=True, exist_ok=True)
    with duckdb.connect() as con:
        con.execute("SET threads = 1")  # the row positions follow the file's own order
        for month in MONTHS:
            print(f"{month}: {write_month(con, month):,} flights")


if __name__ == "__main__":
    main()
