"""The one-off converter for UCI Online Retail: Excel in, the loader's CSV out (D-076).

Each test writes a tiny workbook with DuckDB's own excel extension, shaped like the real
file: invoice numbers as text, every other value a plain number, dates as Excel day numbers.
"""

from datetime import datetime

import duckdb
import pytest

from scripts.online_retail_to_csv import convert


def _excel_loads() -> bool:
    try:
        duckdb.connect().execute("LOAD excel")
    except duckdb.Error:
        return False
    return True


pytestmark = pytest.mark.skipif(not _excel_loads(), reason="DuckDB's excel extension not installed")

ROWS = [
    ("536365", "85123A", "PLAIN", 6, 40513.351388888892, 2.55, 17850, "United Kingdom"),
    ("536366", "71053", "A, B", 6, 40513.999988, 3.39, None, "France"),
    ("C536379", "D", 'SAY "HI"', -1, 40513.40347222222, 27.5, 14527, "United Kingdom"),
    ("536367", "22752", "TWO\nLINES", 2, 40514.5, 7.65, 13047, "EIRE"),
]
COLUMNS = "InvoiceNo, StockCode, Description, Quantity, InvoiceDate, UnitPrice, CustomerID, Country"


@pytest.fixture
def files(tmp_path):
    xlsx, csv = tmp_path / "Online Retail.xlsx", tmp_path / "online_retail.csv"
    con = duckdb.connect()
    con.execute("LOAD excel")
    con.execute(
        "CREATE TABLE t (InvoiceNo VARCHAR, StockCode VARCHAR, Description VARCHAR, "
        "Quantity DOUBLE, InvoiceDate DOUBLE, UnitPrice DOUBLE, CustomerID DOUBLE, Country VARCHAR)"
    )
    con.executemany("INSERT INTO t VALUES (?, ?, ?, ?, ?, ?, ?, ?)", ROWS)
    con.execute(
        f"COPY (SELECT {COLUMNS} FROM t) TO '{xlsx.as_posix()}' WITH (FORMAT xlsx, HEADER true)"
    )
    return xlsx, csv


def read_back(csv, column):
    types = (
        "{'InvoiceNo': 'VARCHAR', 'StockCode': 'VARCHAR', 'CustomerID': 'VARCHAR', "
        "'InvoiceDate': 'TIMESTAMP', 'UnitPrice': 'DOUBLE'}"
    )
    sql = f"SELECT \"{column}\" FROM read_csv('{csv.as_posix()}', header = true, types = {types}) ORDER BY line_id"
    return [row[0] for row in duckdb.connect().execute(sql).fetchall()]


def test_rows_survive_commas_quotes_and_line_breaks(files):
    xlsx, csv = files
    assert convert(xlsx, csv, expected_rows=4) == 4
    assert read_back(csv, "Description") == ["PLAIN", "A, B", 'SAY "HI"', "TWO\nLINES"]


def test_line_id_is_the_row_position(files):
    xlsx, csv = files
    convert(xlsx, csv, expected_rows=4)
    assert read_back(csv, "line_id") == [1, 2, 3, 4]
    assert read_back(csv, "InvoiceNo") == ["536365", "536366", "C536379", "536367"]


def test_a_day_number_just_before_midnight_stays_on_its_day(files):
    xlsx, csv = files
    convert(xlsx, csv, expected_rows=4)
    assert read_back(csv, "InvoiceDate")[:2] == [
        datetime(2010, 12, 1, 8, 26),
        datetime(2010, 12, 1, 23, 59, 59),
    ]


def test_a_cancellation_number_and_a_missing_customer_are_kept(files):
    xlsx, csv = files
    convert(xlsx, csv, expected_rows=4)
    assert read_back(csv, "InvoiceNo")[2] == "C536379" and read_back(csv, "Quantity")[2] == -1
    assert read_back(csv, "CustomerID") == ["17850", None, "14527", "13047"]
    assert read_back(csv, "UnitPrice") == [2.55, 3.39, 27.5, 7.65]


def test_a_wrong_row_count_is_refused(files):
    xlsx, csv = files
    with pytest.raises(ValueError, match="expected 541909"):
        convert(xlsx, csv)
    assert not csv.exists()
