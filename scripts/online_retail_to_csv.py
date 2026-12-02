"""One-off: UCI Online Retail's Excel file -> the CSV Sherlog's loader reads (D-076).

    python scripts/online_retail_to_csv.py [XLSX] [CSV]

Defaults: data/raw/online_retail/Online Retail.xlsx -> online_retail.csv beside it.
The raw file is not in this repository (see LICENSE-DATA.md for where to download it).

What it does, and nothing else:
  - reads every cell as text, so invoice numbers such as C536379 are kept;
  - turns the Excel day number in InvoiceDate into a timestamp, to the second;
  - writes Quantity as a whole number and UnitPrice as a number;
  - adds `line_id`, the row's position in the file (1, 2, 3, ...). The raw file has no
    unique key: an invoice can list the same stock code twice.
No value is changed and no row is dropped. It refuses to write if the row count is not
the published 541,909.

Needs DuckDB's `excel` extension, which DuckDB downloads once on first use.
"""

import sys
from pathlib import Path

import duckdb

EXPECTED_ROWS = 541909  # the count UCI publishes for this dataset
EXCEL_DAY_ZERO = "1899-12-30"  # Excel's day 0 on Windows


def _quote(text: str) -> str:
    return "'" + text.replace("'", "''") + "'"


def convert(xlsx: Path, csv: Path, expected_rows: int | None = EXPECTED_ROWS) -> int:
    """Write `csv` from `xlsx` and return its row count. Raises ValueError, writing
    nothing, if the count is not `expected_rows` (None: any count)."""
    con = duckdb.connect()
    con.execute("INSTALL excel")
    con.execute("LOAD excel")
    con.execute(
        f"CREATE TABLE raw AS SELECT row_number() OVER () AS line_id, * "
        f"FROM read_xlsx({_quote(str(xlsx))}, header = true, all_varchar = true)"
    )
    rows = con.execute("SELECT COUNT(*) FROM raw").fetchone()[0]
    if expected_rows is not None and rows != expected_rows:
        raise ValueError(f"{xlsx.name}: expected {expected_rows} rows, found {rows}")
    seconds = "CAST(round(CAST(InvoiceDate AS DOUBLE) * 86400) AS BIGINT)"
    con.execute(
        f"""
        COPY (
            SELECT line_id,
                   InvoiceNo,
                   StockCode,
                   Description,
                   CAST(CAST(Quantity AS DOUBLE) AS INTEGER) AS Quantity,
                   TIMESTAMP '{EXCEL_DAY_ZERO}' + to_seconds({seconds}) AS InvoiceDate,
                   CAST(UnitPrice AS DOUBLE) AS UnitPrice,
                   split_part(CustomerID, '.', 1) AS CustomerID,
                   Country
            FROM raw
            ORDER BY line_id
        ) TO {_quote(str(csv))} (HEADER, DELIMITER ',')
        """
    )
    return rows


def main(argv: list[str]) -> int:
    folder = Path(__file__).resolve().parents[1] / "data" / "raw" / "online_retail"
    xlsx = Path(argv[1]) if len(argv) > 1 else folder / "Online Retail.xlsx"
    csv = Path(argv[2]) if len(argv) > 2 else xlsx.with_name("online_retail.csv")
    if not xlsx.is_file():
        print(f"not found: {xlsx} (see LICENSE-DATA.md)", file=sys.stderr)
        return 2
    try:
        rows = convert(xlsx, csv)
    except (ValueError, duckdb.Error) as error:
        print(str(error).splitlines()[0], file=sys.stderr)
        return 2
    print(f"wrote {rows} rows to {csv}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
