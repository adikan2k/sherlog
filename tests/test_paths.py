from agent import paths
from tests import toy


def test_data_dir_reads_env(monkeypatch, tmp_path):
    monkeypatch.setenv("SHERLOG_DATA_DIR", str(tmp_path))
    assert paths.data_dir() == tmp_path
    assert paths.base_db("toy") == tmp_path / "toy" / "base.duckdb"


def test_data_dir_falls_back_to_repo(monkeypatch):
    monkeypatch.delenv("SHERLOG_DATA_DIR", raising=False)
    assert paths.data_dir() == paths.repo_root() / "data"


def test_config_folders_are_per_dataset():
    assert paths.dataset_dir("toy") == paths.repo_root() / "semantic" / "toy"
    assert paths.context_src_dir("toy") == paths.repo_root() / "context" / "toy"


def test_toy_raw_is_deterministic(tmp_path):
    toy.write_toy_raw(tmp_path / "a")
    toy.write_toy_raw(tmp_path / "b")
    assert (tmp_path / "a" / "sales.csv").read_bytes() == (
        tmp_path / "b" / "sales.csv"
    ).read_bytes()
    rows = (tmp_path / "a" / "sales.csv").read_text().splitlines()
    # 20 rows a day, plus one extra on each of the 70 days where the day index divides by 3
    assert len(rows) - 1 == 30 * 7 * 20 + 70


def test_toy_first_rows_follow_the_rule(tmp_path):
    toy.write_toy_raw(tmp_path)
    rows = (tmp_path / "sales.csv").read_text().splitlines()
    assert rows[0] == "sale_id,sold_at,region,channel,amount,late"
    # day 0 has the extra north/web row, so 7 north/web rows come first
    assert rows[1] == "1,2024-01-01 12:00:00,north,web,10.0,false"
    assert rows[5] == "5,2024-01-01 12:00:00,north,web,10.0,true"  # every 5th north row is late
    assert rows[8] == "8,2024-01-01 12:00:00,north,app,10.0,false"
