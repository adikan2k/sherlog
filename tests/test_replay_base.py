"""The calibration database: a dataset's archive up to a day, loaded as its base (D-082)."""

from datetime import date

import duckdb

from agent.config import load_config
from scripts.replay_base import build_base
from tests.replay_world import write_archive, write_config

UNTIL = date(2024, 3, 15)


def test_the_base_holds_every_row_up_to_the_day_and_none_after(tmp_path):
    config = load_config(write_config(tmp_path / "config"))
    archive = write_archive(tmp_path / "archive")
    db = tmp_path / "base.duckdb"
    rows = build_base(config, archive, tmp_path / "landing", db, UNTIL)
    with duckdb.connect(str(db), read_only=True) as con:
        first, last, n = con.execute(
            "SELECT MIN(CAST(sold_at AS DATE)), MAX(CAST(sold_at AS DATE)), COUNT(*) FROM sales"
        ).fetchone()
    assert (first, last) == (config.data_start, UNTIL)
    assert n == rows
    assert sorted(p.name for p in (tmp_path / "landing" / "sales").iterdir()) == [
        "2024-01.parquet",
        "2024-02.parquet",
        "2024-03.parquet",
    ]
