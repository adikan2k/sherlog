"""Checks on the real UCI Online Retail database (D-076). Skipped where it is not loaded."""

from datetime import date, timedelta

import pytest

from agent.config import load_config
from agent.context import open_context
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
    assert scalar(ctx, "SELECT COUNT(DISTINCT invoice) FROM invoice_facts") == 25900


def test_cancellations_are_the_c_invoices(ctx):
    assert scalar(ctx, "SELECT SUM(is_cancellation) FROM invoice_facts") == 3836
    assert scalar(ctx, "SELECT COUNT(*) FROM invoice_facts WHERE kind = 'cancellation'") == 3836
    others = "SELECT COUNT(*) FROM invoice_facts WHERE kind = 'other' AND invoice LIKE 'A%'"
    assert scalar(ctx, others) == 3
    assert (
        scalar(ctx, "SELECT COUNT(*) FROM invoice_facts WHERE kind = 'sale' AND invoice LIKE 'C%'")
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
    with_lines = scalar(ctx, "SELECT COUNT(DISTINCT invoice) FROM line_facts")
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
    differing = """SELECT COUNT(*) FROM line_facts l JOIN invoice_facts f USING (invoice)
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
