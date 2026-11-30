"""The SQL guard (decision D-034). The agent's fallback query passes this before it runs.

Rules, checked by parsing the SQL with sqlglot, never by matching text:
  - exactly one statement;
  - a SELECT (or a UNION of SELECTs): no ATTACH, COPY, PRAGMA, INSERT or anything else;
  - every table is a configured table or view, or a CTE the statement defines itself;
  - no table function, so no read_csv('...') or any other way to reach a file;
  - a LIMIT, added if missing and lowered to 1,000 at most.
It then runs on the read-only connection, interrupted after 5 seconds.
"""

import threading

import duckdb
import sqlglot
from sqlglot import exp

from agent.config import DatasetConfig

MAX_LIMIT = 1000
TIMEOUT_S = 5.0


class SqlRejected(ValueError):
    def __init__(self, reason: str):
        super().__init__(reason)
        self.reason = reason


def allowed_tables(config: DatasetConfig) -> set[str]:
    """The tables and views a guarded query may read: everything configured, nothing else."""
    return {name.lower() for name in [*config.tables, *config.views]}


def guard_sql(sql: str, allowed: set[str], max_limit: int = MAX_LIMIT) -> str:
    """The query, rewritten with a safe LIMIT, or SqlRejected with the reason."""
    try:
        statements = [s for s in sqlglot.parse(sql, read="duckdb") if s is not None]
    except sqlglot.errors.ParseError as error:
        raise SqlRejected(f"could not parse the query: {str(error).splitlines()[0]}") from error
    if len(statements) != 1:
        raise SqlRejected(f"exactly one statement is allowed; found {len(statements)}")
    tree = statements[0]
    if not isinstance(tree, exp.Query) or tree.find(exp.Command) is not None:
        raise SqlRejected(f"only SELECT queries are allowed; found {type(tree).__name__}")

    ctes = {cte.alias_or_name.lower() for cte in tree.find_all(exp.CTE)}
    for table in tree.find_all(exp.Table):
        if not isinstance(table.this, exp.Identifier):
            raise SqlRejected("table functions are not allowed: they can read files")
        name = table.name.lower()
        if name not in ctes and name not in allowed:
            raise SqlRejected(f"table {name} is not one the agent may read")

    limit = tree.args.get("limit")
    current = None
    if limit is not None and isinstance(limit.expression, exp.Literal):
        current = int(limit.expression.this)
    if current is None or current > max_limit:
        tree = tree.limit(max_limit)
    return tree.sql(dialect="duckdb")


def run_guarded(
    con: duckdb.DuckDBPyConnection,
    sql: str,
    allowed: set[str],
    timeout_s: float = TIMEOUT_S,
) -> list[tuple]:
    """Guard the query, then run it, interrupting it after timeout_s seconds."""
    safe = guard_sql(sql, allowed)
    timer = threading.Timer(timeout_s, con.interrupt)
    timer.start()
    try:
        return con.execute(safe).fetchall()
    except duckdb.InterruptException as error:
        raise SqlRejected(f"timeout: the query ran longer than {timeout_s:g} seconds") from error
    finally:
        timer.cancel()
