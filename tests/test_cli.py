import duckdb

from agent.cli import main
from tests import toy


def load_args(tmp_path, raw="raw"):
    return [
        "load",
        "--dataset",
        "toy",
        "--config",
        str(toy.TOY_DIR),
        "--raw",
        str(tmp_path / raw),
        "--db",
        str(tmp_path / "t.duckdb"),
    ]


def test_load_command_builds_the_database(tmp_path, capsys):
    toy.write_toy_raw(tmp_path / "raw")
    assert main(load_args(tmp_path)) == 0
    out = capsys.readouterr().out
    assert "sales" in out and "4,270" in out and "fingerprint" in out
    with duckdb.connect(str(tmp_path / "t.duckdb"), read_only=True) as con:
        assert con.execute("SELECT COUNT(*) FROM sales").fetchone()[0] == 4270


def test_load_command_reports_a_missing_file(tmp_path, capsys):  # Review Focus 4
    assert main(load_args(tmp_path, raw="nowhere")) == 2
    err = capsys.readouterr().err
    assert "sales.csv" in err
    assert "Traceback" not in err
