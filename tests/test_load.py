from datetime import date

import duckdb
import pytest

from agent.config import ReplayConfig, TableConfig
from agent.load import LoadError, load_dataset
from tests import toy


def test_loads_toy(toy_config, tmp_path):
    toy.write_toy_raw(tmp_path / "raw")
    report = load_dataset(toy_config, tmp_path / "raw", tmp_path / "t.duckdb")
    assert report.rows == {"sales": 4270}
    with duckdb.connect(str(tmp_path / "t.duckdb"), read_only=True) as con:
        assert con.execute("SELECT COUNT(*) FROM sale_facts").fetchone()[0] == 4270
        stored = con.execute("SELECT value FROM _meta WHERE key = 'fingerprint'").fetchone()[0]
    assert stored == report.fingerprint


def test_no_temporary_file_is_left_behind(toy_config, tmp_path):
    toy.write_toy_raw(tmp_path / "raw")
    load_dataset(toy_config, tmp_path / "raw", tmp_path / "t.duckdb")
    assert [p.name for p in tmp_path.iterdir() if p.is_file()] == ["t.duckdb"]


def test_missing_file_names_it_and_keeps_old_db(toy_config, tmp_path):  # Review Focus 4
    db = tmp_path / "t.duckdb"
    db.write_bytes(b"old")
    with pytest.raises(LoadError, match="sales.csv"):
        load_dataset(toy_config, tmp_path / "empty", db)
    assert db.read_bytes() == b"old"


def test_short_file_reports_expected_rows(toy_config, tmp_path):  # Review Focus 4
    toy.write_toy_raw(tmp_path / "raw", weeks=2)
    cfg = toy_config.model_copy(deep=True)
    cfg.tables["sales"].expected_rows = 4270
    db = tmp_path / "t.duckdb"
    db.write_bytes(b"old")
    with pytest.raises(LoadError, match="expected 4270"):
        load_dataset(cfg, tmp_path / "raw", db)
    assert db.read_bytes() == b"old"
    assert [p.name for p in tmp_path.iterdir() if p.is_file()] == ["t.duckdb"]


def test_duplicate_primary_key_is_rejected(toy_config, tmp_path):
    toy.write_toy_raw(tmp_path / "raw")
    # newline="" keeps the line ending as \n; Windows text mode would write \r\n and mix endings
    with open(tmp_path / "raw" / "sales.csv", "a", encoding="utf-8", newline="") as f:
        f.write("1,2024-01-01 12:00:00,north,web,10.0,false\n")
    with pytest.raises(LoadError, match="primary key"):
        load_dataset(toy_config, tmp_path / "raw", tmp_path / "t.duckdb")


def test_fingerprint_changes_with_data(toy_config, tmp_path):
    toy.write_toy_raw(tmp_path / "a")
    toy.write_toy_raw(tmp_path / "b")
    toy.write_toy_raw(tmp_path / "c", weeks=29)
    a = load_dataset(toy_config, tmp_path / "a", tmp_path / "a.duckdb").fingerprint
    b = load_dataset(toy_config, tmp_path / "b", tmp_path / "b.duckdb").fingerprint
    c = load_dataset(toy_config, tmp_path / "c", tmp_path / "c.duckdb").fingerprint
    assert a == b
    assert a != c


# --- Tables that live in a landing folder (D-082) -------------------------------------------


def landing_config(toy_daily_config):
    table = TableConfig(file="sales/*.parquet", source="landing", primary_key=["sale_id"])
    return toy_daily_config.model_copy(update={"tables": {"sales": table}})


def land(raw_csv, folder, day):
    folder.mkdir(parents=True, exist_ok=True)
    out = folder / f"{day.isoformat()}.parquet"
    with duckdb.connect() as con:
        con.execute(
            f"COPY (SELECT * FROM read_csv('{raw_csv.as_posix()}', header = true, "
            "types = {'sold_at': 'TIMESTAMP', 'amount': 'DOUBLE', 'late': 'BOOLEAN'}) "
            f"WHERE CAST(sold_at AS DATE) = DATE '{day.isoformat()}') TO '{out.as_posix()}' (FORMAT parquet)"
        )
    with duckdb.connect() as con:
        return con.execute(f"SELECT COUNT(*) FROM '{out.as_posix()}'").fetchone()[0]


@pytest.fixture
def raw_csv(tmp_path):
    toy.write_toy_raw(tmp_path / "raw")
    return tmp_path / "raw" / "sales.csv"


def test_a_landing_table_is_a_view_over_its_folder(toy_daily_config, raw_csv, tmp_path):
    landing = tmp_path / "landing"
    rows = land(raw_csv, landing / "sales", date(2024, 1, 1)) + land(
        raw_csv, landing / "sales", date(2024, 1, 2)
    )
    db = tmp_path / "live.duckdb"
    load_dataset(landing_config(toy_daily_config), landing, db)
    with duckdb.connect(str(db), read_only=True) as con:
        assert con.execute("SELECT COUNT(*) FROM sales").fetchone()[0] == rows
        assert con.execute("SELECT COUNT(*) FROM sale_facts").fetchone()[0] == rows


def test_a_day_landed_after_opening_is_seen(toy_daily_config, raw_csv, tmp_path):
    landing = tmp_path / "landing"
    first = land(raw_csv, landing / "sales", date(2024, 1, 1))
    db = tmp_path / "live.duckdb"
    load_dataset(landing_config(toy_daily_config), landing, db)
    with duckdb.connect(str(db), read_only=True) as con:
        assert con.execute("SELECT COUNT(*) FROM sales").fetchone()[0] == first
        second = land(raw_csv, landing / "sales", date(2024, 1, 2))
        assert con.execute("SELECT COUNT(*) FROM sales").fetchone()[0] == first + second


def test_a_landing_table_with_no_files_says_so(toy_daily_config, tmp_path):
    (tmp_path / "landing" / "sales").mkdir(parents=True)
    with pytest.raises(LoadError, match="no files") as err:
        load_dataset(
            landing_config(toy_daily_config), tmp_path / "landing", tmp_path / "live.duckdb"
        )
    assert "sales/*.parquet" in str(err.value)
    assert not (tmp_path / "live.duckdb").exists()


def test_a_replay_must_land_a_landing_table_that_a_pipeline_loads(toy_daily_config):
    config = landing_config(toy_daily_config)
    ok = config.model_copy(update={"replay": ReplayConfig(table="sales", day_column="sold_on")})
    assert type(ok).model_validate(ok.model_dump()).replay.table == "sales"
    bad = toy_daily_config.model_dump() | {"replay": {"table": "sales", "day_column": "sold_on"}}
    with pytest.raises(ValueError, match="not a landing table"):
        type(toy_daily_config).model_validate(bad)
