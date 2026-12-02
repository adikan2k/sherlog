"""Checks on the real UCI Online Retail database (D-076). Skipped where it is not loaded."""

from datetime import date, timedelta

import pytest

from agent.config import load_config
from agent.context import open_context
from agent.metrics import segment_totals, weekly_segments, weekly_series
from agent.paths import base_db, dataset_dir

NAME = "online_retail"
pytestmark = pytest.mark.skipif(
    not base_db(NAME).exists(), reason="Online Retail database not loaded"
)

SEGMENTS = {
    "market": {"United Kingdom", "Europe", "Rest of world"},
    "customer_type": {"registered", "guest"},
    "basket_value": {"0-100", "100-250", "250-500", "500+"},
    "basket_size": {"1-5", "6-20", "21-50", "51+"},
}


@pytest.fixture(scope="module")
def ctx(tmp_path_factory):
    config = load_config(dataset_dir(NAME))
    with open_context(base_db(NAME), config, tmp_path_factory.mktemp("ctx")) as context:
        yield context


def scalar(ctx, sql):
    return ctx.con.execute(sql).fetchone()[0]


def test_invoice_facts_is_one_row_per_invoice(ctx):
    invoices = scalar(ctx, 'SELECT COUNT(DISTINCT "InvoiceNo") FROM invoice_lines')
    assert scalar(ctx, "SELECT COUNT(*) FROM invoice_facts") == invoices == 25900
    assert scalar(ctx, 'SELECT COUNT(DISTINCT "InvoiceNo") FROM invoice_facts') == 25900


def test_cancellations_are_the_c_invoices(ctx):
    assert scalar(ctx, "SELECT SUM(is_cancellation) FROM invoice_facts") == 3836
    assert scalar(ctx, "SELECT COUNT(*) FROM invoice_facts WHERE kind = 'cancellation'") == 3836
    others = "SELECT COUNT(*) FROM invoice_facts WHERE kind = 'other' AND \"InvoiceNo\" LIKE 'A%'"
    assert scalar(ctx, others) == 3
    assert (
        scalar(
            ctx,
            "SELECT COUNT(*) FROM invoice_facts WHERE kind = 'sale' AND \"InvoiceNo\" LIKE 'C%'",
        )
        == 0
    )


def test_a_sale_line_has_a_digit_invoice_a_positive_quantity_and_price(ctx):
    raw = scalar(
        ctx,
        """SELECT COUNT(*) FROM invoice_lines WHERE regexp_matches("InvoiceNo", '^[0-9]+$')
           AND "Quantity" > 0 AND "UnitPrice" > 0""",
    )
    assert scalar(ctx, "SELECT COUNT(*) FROM line_facts") == raw
    assert scalar(ctx, "SELECT COUNT(DISTINCT line_id) FROM line_facts") == raw


def test_a_sale_invoice_is_one_with_a_sale_line(ctx):
    with_lines = scalar(ctx, 'SELECT COUNT(DISTINCT "InvoiceNo") FROM line_facts')
    assert scalar(ctx, "SELECT COUNT(*) FROM invoice_facts WHERE kind = 'sale'") == with_lines


def test_every_invoice_has_all_four_dimensions(ctx):
    for dimension, allowed in SEGMENTS.items():
        found = {
            r[0]
            for r in ctx.con.execute(f"SELECT DISTINCT {dimension} FROM invoice_facts").fetchall()
        }
        assert found == allowed, dimension


def test_a_cancellation_with_no_goods_value_still_has_a_band(ctx):
    missing = "SELECT COUNT(*) FROM invoice_facts WHERE basket_value IS NULL OR basket_size IS NULL"
    assert scalar(ctx, missing) == 0
    assert (
        scalar(
            ctx, "SELECT COUNT(*) FROM invoice_facts WHERE market IS NULL OR customer_type IS NULL"
        )
        == 0
    )


def test_the_uk_is_about_nine_invoices_in_ten(ctx):
    share = scalar(
        ctx,
        "SELECT AVG(CASE WHEN market = 'United Kingdom' THEN 1.0 ELSE 0 END) "
        "FROM invoice_facts WHERE kind = 'sale'",
    )
    assert 0.89 < share < 0.92  # measured 0.903 on 2026-12-02


def test_line_facts_carries_its_invoices_dimensions(ctx):
    differing = """SELECT COUNT(*) FROM line_facts l JOIN invoice_facts f USING ("InvoiceNo")
                   WHERE l.market <> f.market OR l.customer_type <> f.customer_type
                      OR l.basket_value <> f.basket_value OR l.basket_size <> f.basket_size
                      OR l.invoiced_on <> f.invoiced_on"""
    assert scalar(ctx, differing) == 0


def test_line_values_add_up_to_the_raw_sales(ctx):
    raw = scalar(
        ctx,
        """SELECT SUM("Quantity" * "UnitPrice") FROM invoice_lines
           WHERE regexp_matches("InvoiceNo", '^[0-9]+$') AND "Quantity" > 0 AND "UnitPrice" > 0""",
    )
    assert scalar(ctx, "SELECT SUM(line_value) FROM line_facts") == pytest.approx(raw)


def test_the_declared_primary_key_is_unique(ctx):
    assert scalar(ctx, "SELECT COUNT(DISTINCT line_id) FROM invoice_lines") == 541909


def test_every_usable_week_has_sale_invoices(ctx):
    week = ctx.config.data_start
    while week <= ctx.config.data_end:
        n = scalar(
            ctx,
            f"SELECT COUNT(*) FROM invoice_facts WHERE kind = 'sale' "
            f"AND invoiced_on >= DATE '{week}' AND invoiced_on < DATE '{week + timedelta(days=7)}'",
        )
        assert n >= 150, week  # the thinnest usable week has 213 (measured 2026-12-02)
        week += timedelta(days=7)
    assert ctx.config.data_start == date(2011, 1, 3) and ctx.config.data_end == date(2011, 11, 28)


# --- the three metrics (Task 3) --------------------------------------------------------

MID_2011 = date(2011, 6, 13)


def test_there_are_three_metrics_one_of_each_kind(ctx):
    kinds = {name: m.kind for name, m in ctx.config.metrics.items()}
    assert kinds == {"invoices": "count", "revenue": "sum", "cancellation_rate": "ratio"}
    assert ctx.config.metrics["cancellation_rate"].change_as == "points"
    for m in ctx.config.metrics.values():
        assert m.dimensions == list(SEGMENTS) and m.depends_on == ["invoice_lines"]


def test_segments_add_up_to_the_total(ctx):
    for metric in ctx.config.metrics.values():
        if metric.kind == "ratio":
            continue
        total, _ = weekly_series(ctx.con, metric, MID_2011, MID_2011)
        for dimension in metric.dimensions:
            end = MID_2011 + timedelta(days=7)
            segments, _ = segment_totals(ctx.con, metric, dimension, MID_2011, end)
            added = sum(num for num, _ in segments.values())
            assert added == pytest.approx(total[MID_2011].num), f"{metric.name} by {dimension}"


def test_ratio_denominators_add_up(ctx):
    metric = ctx.config.metrics["cancellation_rate"]
    total, _ = weekly_series(ctx.con, metric, MID_2011, MID_2011)
    for dimension in metric.dimensions:
        end = MID_2011 + timedelta(days=7)
        segments, _ = segment_totals(ctx.con, metric, dimension, MID_2011, end)
        assert sum(den for _, den in segments.values()) == total[MID_2011].den, dimension


def test_the_june_week_matches_the_raw_table(ctx):
    # the week of 2011-06-13, counted straight from the raw lines
    raw = ctx.con.execute(
        """SELECT COUNT(DISTINCT "InvoiceNo"), SUM("Quantity" * "UnitPrice") FROM invoice_lines
           WHERE regexp_matches("InvoiceNo", '^[0-9]+$') AND "Quantity" > 0 AND "UnitPrice" > 0
             AND "InvoiceDate" >= DATE '2011-06-13' AND "InvoiceDate" < DATE '2011-06-20'"""
    ).fetchone()
    invoices, _ = weekly_series(ctx.con, ctx.config.metrics["invoices"], MID_2011, MID_2011)
    revenue, _ = weekly_series(ctx.con, ctx.config.metrics["revenue"], MID_2011, MID_2011)
    assert invoices[MID_2011].value == raw[0] == 370  # measured 2026-12-02
    assert revenue[MID_2011].value == pytest.approx(raw[1])


def test_a_segment_with_no_invoices_has_no_rate(ctx):
    metric = ctx.config.metrics["cancellation_rate"]
    start, end = ctx.config.data_start, ctx.config.data_end
    for dimension in metric.dimensions:
        segments, _ = weekly_segments(ctx.con, metric, dimension, start, end)
        for name, series in segments.items():
            for week, v in series.items():
                assert v.value is None or 0 <= v.value <= 1, (dimension, name, week)
                assert (v.value is None) == (not v.den), (dimension, name, week)


# --- the simulated context (Task 4). These need no database. ---------------------------


def test_every_metric_table_pipeline_and_dimension_has_an_owner():
    import yaml

    from agent.paths import context_src_dir

    config = load_config(dataset_dir(NAME))
    owners = yaml.safe_load((context_src_dir(NAME) / "owners.yaml").read_text(encoding="utf-8"))
    teams = set(owners["teams"])
    assert set(owners["metrics"]) == set(config.metrics)
    assert set(owners["tables"]) == set(config.tables)
    assert set(owners["pipelines"]) == set(config.pipelines)
    assert set(owners["dimensions"]) == set(SEGMENTS)
    assert set(owners["dashboards"]) == {f"{m}_weekly" for m in config.metrics}
    for group in ("metrics", "tables", "pipelines", "dimensions", "dashboards"):
        assert set(owners[group].values()) <= teams, group


def test_the_calendar_holds_the_five_public_holidays_of_2011():
    from agent.calendar import load_events
    from agent.paths import context_src_dir

    events = {e.id: (e.start, e.end) for e in load_events(context_src_dir(NAME))}
    assert events == {
        "easter_2011": (date(2011, 4, 22), date(2011, 4, 25)),
        "royal_wedding_2011": (date(2011, 4, 29), date(2011, 4, 29)),
        "early_may_bank_holiday_2011": (date(2011, 5, 2), date(2011, 5, 2)),
        "spring_bank_holiday_2011": (date(2011, 5, 30), date(2011, 5, 30)),
        "summer_bank_holiday_2011": (date(2011, 8, 29), date(2011, 8, 29)),
    }


def test_the_background_change_log_is_simulated_and_inside_the_data():
    import json

    from agent.paths import context_src_dir

    lines = (context_src_dir(NAME) / "changelog.jsonl").read_text(encoding="utf-8").splitlines()
    entries = [json.loads(line) for line in lines]
    assert len(entries) == 140  # 80 technical and 60 harmless business entries, as on Olist
    assert all(e["simulated"] is True for e in entries)
    assert all("2010-12-01" <= e["date"] <= "2011-12-09" for e in entries)
    assert {e["kind"] for e in entries} >= {"business_change", "pipeline_deploy"}
