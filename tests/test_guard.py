"""The SQL guard: one read-only SELECT on allowed tables, with a LIMIT and a timeout (D-034).
Review Focus 2: hostile input is rejected with its reason and nothing runs."""

import pytest

from agent.guard import SqlRejected, guard_sql, run_guarded

ALLOWED = {"sales", "sale_facts"}


def rejected(sql):
    with pytest.raises(SqlRejected) as info:
        guard_sql(sql, ALLOWED)
    return info.value.reason


def test_plain_select_gets_a_limit():
    assert guard_sql("SELECT region FROM sales", ALLOWED).endswith("LIMIT 1000")


def test_big_limit_is_lowered():
    assert guard_sql("SELECT * FROM sales LIMIT 5000", ALLOWED).endswith("LIMIT 1000")
    assert guard_sql("SELECT * FROM sales LIMIT 10", ALLOWED).endswith("LIMIT 10")


def test_cte_names_are_allowed():
    sql = "WITH n AS (SELECT * FROM sales WHERE region = 'north') SELECT COUNT(*) FROM n"
    assert "LIMIT" in guard_sql(sql, ALLOWED)


def test_union_of_selects_is_allowed():
    guard_sql("SELECT 1 AS x FROM sales UNION SELECT 2 FROM sale_facts", ALLOWED)


def test_unordered_query_gets_order_by_all():  # F-014, D-054
    assert guard_sql("SELECT region FROM sales", ALLOWED).endswith("ORDER BY ALL LIMIT 1000")
    union = guard_sql("SELECT 1 AS x FROM sales UNION SELECT 2 FROM sale_facts", ALLOWED)
    assert union.endswith("ORDER BY ALL LIMIT 1000")
    # the CTE is left alone; the order goes on the query's top level
    cte = guard_sql("WITH n AS (SELECT region FROM sales) SELECT * FROM n", ALLOWED)
    assert cte.count("ORDER BY") == 1 and cte.endswith("ORDER BY ALL LIMIT 1000")


def test_models_own_order_is_kept():
    out = guard_sql("SELECT region, sold_at FROM sales ORDER BY sold_at DESC LIMIT 5", ALLOWED)
    assert out.endswith("ORDER BY sold_at DESC LIMIT 5") and "ALL" not in out


def test_unordered_rows_come_back_in_one_order(toy_ctx):
    # without an order, which rows a LIMIT keeps is up to DuckDB; with ORDER BY ALL it is not
    sql = "SELECT region, channel, SUM(amount) AS total FROM sales GROUP BY region, channel LIMIT 3"
    rows = run_guarded(toy_ctx.con, sql, ALLOWED)
    assert rows == sorted(run_guarded(toy_ctx.con, sql.replace(" LIMIT 3", ""), ALLOWED))[:3]


def test_rejects_two_statements():
    assert "one statement" in rejected("SELECT 1 FROM sales; SELECT 2 FROM sales")


def test_rejects_hidden_second_statement_after_comment():
    assert "one statement" in rejected("SELECT 1 FROM sales -- harmless\n; DROP TABLE sales")


def test_rejects_attach():
    assert "SELECT" in rejected("ATTACH 'other.duckdb' AS other")


def test_rejects_copy():
    assert "SELECT" in rejected("COPY sales TO 'out.csv'")


def test_rejects_pragma():
    assert "SELECT" in rejected("PRAGMA version")


def test_rejects_insert():
    assert "SELECT" in rejected("INSERT INTO sales VALUES (1)")


def test_rejects_read_csv():
    assert "file" in rejected("SELECT * FROM read_csv('C:/secrets.csv')")


def test_rejects_unknown_table():
    assert "_meta" in rejected("SELECT * FROM _meta")


def test_cte_named_like_a_real_table_still_checked():  # Review Focus 2
    assert "secret" in rejected("WITH sales AS (SELECT * FROM secret) SELECT * FROM sales")


def test_rejects_unparseable():
    assert "parse" in rejected("SELEKT nonsense FROM")


def test_runs_on_the_read_only_connection(toy_ctx):
    rows = run_guarded(toy_ctx.con, "SELECT COUNT(*) FROM sales", ALLOWED)
    assert rows == [(4270,)]


def test_timeout(toy_ctx):
    slow = "SELECT COUNT(*) FROM sales a, sales b, sales c"
    with pytest.raises(SqlRejected, match="timeout"):
        run_guarded(toy_ctx.con, slow, ALLOWED, timeout_s=0.05)
