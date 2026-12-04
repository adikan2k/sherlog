"""The olist_wide dataset (D-091): Olist read through wider views, for the test of who picks
the columns to scan. Everything but the views and the new columns' owners is Olist's own."""

import duckdb
import pytest
import yaml

from agent.config import load_config
from agent.paths import base_db, context_src_dir, dataset_dir

CAUSE_COLUMNS = ("installments_band", "review_score", "weight_band", "freight_band")


def _owners(dataset: str) -> dict:
    path = context_src_dir(dataset) / "owners.yaml"
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def test_olist_wide_is_olist_with_wider_views():
    wide, base = load_config(dataset_dir("olist_wide")), load_config(dataset_dir("olist"))
    assert wide.dataset == "olist_wide"
    assert wide.tables == base.tables and wide.pipelines == base.pipelines
    assert (wide.data_start, wide.data_end, wide.aliases) == (
        base.data_start,
        base.data_end,
        base.aliases,
    )
    # the hand arm is today's list, and every other metric field is Olist's
    assert {n: m.model_dump() for n, m in wide.metrics.items()} == {
        n: m.model_dump() for n, m in base.metrics.items()
    }
    assert set(wide.views) == set(base.views)


def test_new_cause_columns_have_their_own_simulated_owners():
    wide, base = _owners("olist_wide"), _owners("olist")
    hand = set(base["dimensions"].values())
    for column in CAUSE_COLUMNS:
        assert wide["dimensions"][column] not in hand
    assert {k: v for k, v in wide["dimensions"].items() if k not in CAUSE_COLUMNS} == base[
        "dimensions"
    ]
    assert {k: v for k, v in wide.items() if k != "dimensions"} == {
        k: v for k, v in base.items() if k != "dimensions"
    }


@pytest.mark.skipif(
    not (base_db("olist").is_file() and base_db("olist_wide").is_file()),
    reason="the base databases are not built here",
)
@pytest.mark.parametrize("view", ["order_facts", "item_facts"])
def test_wide_views_keep_every_old_column(view):
    with (
        duckdb.connect(str(base_db("olist")), read_only=True) as old,
        duckdb.connect(str(base_db("olist_wide")), read_only=True) as wide,
    ):
        columns = [c for c, *_ in old.execute(f"DESCRIBE {view}").fetchall()]
        new = {c for c, *_ in wide.execute(f"DESCRIBE {view}").fetchall()}
        assert set(columns) <= new
        assert {*CAUSE_COLUMNS} <= new
        query = f"SELECT {', '.join(columns)} FROM {view} ORDER BY ALL"
        assert old.execute(query).fetchall() == wide.execute(query).fetchall()
