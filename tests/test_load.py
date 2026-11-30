import duckdb
import pytest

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
