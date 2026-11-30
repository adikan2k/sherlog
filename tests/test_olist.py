"""Checks on the real Olist database. Skipped on a machine where it has not been loaded."""

from datetime import date, timedelta

import pytest

from agent.config import load_config
from agent.context import open_context
from agent.metrics import segment_totals, weekly_series
from agent.paths import base_db, dataset_dir

pytestmark = [
    pytest.mark.olist,
    pytest.mark.skipif(not base_db("olist").exists(), reason="Olist database not loaded"),
]

MID_2018 = date(2018, 6, 11)


@pytest.fixture(scope="module")
def ctx(tmp_path_factory):
    config = load_config(dataset_dir("olist"))
    with open_context(base_db("olist"), config, tmp_path_factory.mktemp("ctx")) as context:
        yield context


def test_order_facts_is_one_row_per_order(ctx):
    rows, orders = ctx.con.execute(
        "SELECT COUNT(*), COUNT(DISTINCT order_id) FROM order_facts"
    ).fetchone()
    assert rows == orders == ctx.config.tables["orders"].expected_rows


def test_item_facts_is_one_row_per_item(ctx):
    rows = ctx.con.execute("SELECT COUNT(*) FROM item_facts").fetchone()[0]
    assert rows == ctx.config.tables["order_items"].expected_rows


def test_segments_add_up(ctx):
    for metric in ctx.config.metrics.values():
        if metric.kind == "ratio":
            continue
        total, _ = weekly_series(ctx.con, metric, MID_2018, MID_2018)
        for dimension in metric.dimensions:
            segments, _ = segment_totals(
                ctx.con, metric, dimension, MID_2018, MID_2018 + timedelta(days=7)
            )
            assert sum(num for num, _ in segments.values()) == pytest.approx(total[MID_2018].num), (
                f"{metric.name} by {dimension}"
            )


def test_ratio_denominators_add_up(ctx):
    for metric in ctx.config.metrics.values():
        if metric.kind != "ratio":
            continue
        total, _ = weekly_series(ctx.con, metric, MID_2018, MID_2018)
        for dimension in metric.dimensions:
            segments, _ = segment_totals(
                ctx.con, metric, dimension, MID_2018, MID_2018 + timedelta(days=7)
            )
            assert sum(den for _, den in segments.values()) == total[MID_2018].den


def test_declared_primary_keys_are_unique(ctx):
    for name, table in ctx.config.tables.items():
        if not table.primary_key:
            continue
        key = ", ".join(table.primary_key)
        repeated = ctx.con.execute(
            f"SELECT COUNT(*) FROM (SELECT 1 FROM {name} GROUP BY {key} HAVING COUNT(*) > 1)"
        ).fetchone()[0]
        assert repeated == 0, name


def test_every_week_in_range_has_orders(ctx):
    series, _ = weekly_series(
        ctx.con, ctx.config.metrics["orders"], ctx.config.data_start, ctx.config.data_end
    )
    assert min(v.value for v in series.values()) > 0
