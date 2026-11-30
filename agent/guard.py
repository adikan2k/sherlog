"""The SQL guard (decision D-034). The agent's fallback query passes this before it runs.

Rules, checked by parsing the SQL with sqlglot, never by matching text:
  - exactly one statement;
  - a SELECT (or a UNION of SELECTs): no ATTACH, COPY, PRAGMA, INSERT or anything else;
  - every table is a configured table or view, named without a schema, or a CTE from
    the query's one top-level WITH, defined before it is used;
  - at least one configured table is read (so a constant cannot pose as evidence);
  - no table function and no file, SQL-string or settings function (read_csv, query,
    getenv, LATERAL over a function...), so nothing reaches a file;
  - a LIMIT of whole rows, added if missing and lowered to 1,000 at most;
  - ORDER BY ALL when the query has no ORDER BY, and the output column numbers appended
    to the model's own ORDER BY as tie-breakers, so its rows (and which ones the LIMIT
    keeps) come back in one order on every run (D-054).
It then runs on the read-only connection, interrupted after 5 seconds.
"""

import threading

import duckdb
import sqlglot
from sqlglot import exp

from agent.config import DatasetConfig

MAX_LIMIT = 1000
TIMEOUT_S = 5.0
# functions that read files, run SQL from a string, or expose settings (final review C3)
BLOCKED_FUNCTIONS = (
    "read_",
    "parquet_",
    "glob",
    "sniff_",
    "duckdb_",
    "pragma_",
    "getenv",
    "current_setting",
    "query",
    "iceberg_",
    "delta_",
)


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

    for func in tree.find_all(exp.Func):
        name = (func.name if isinstance(func, exp.Anonymous) else func.sql_name()).lower()
        if name.startswith(BLOCKED_FUNCTIONS):
            raise SqlRejected(f"function {name} is not allowed: it can reach files or settings")
    for lateral in tree.find_all(exp.Lateral):
        if not isinstance(lateral.this, exp.Subquery):
            raise SqlRejected("LATERAL is allowed only over a subquery")

    top = tree.args.get("with_")
    if any(w is not top for w in tree.find_all(exp.With)):
        raise SqlRejected("a WITH clause is allowed only at the start of the query")
    defined: set[str] = set()
    real = 0

    def check(table: exp.Table, visible: set[str]) -> None:
        nonlocal real
        if not isinstance(table.this, exp.Identifier):
            raise SqlRejected("table functions are not allowed: they can read files")
        if table.args.get("db") or table.args.get("catalog"):
            raise SqlRejected(f"name the table without a schema: {table.sql(dialect='duckdb')}")
        name = table.name.lower()
        if name in visible:
            return
        if name not in allowed:
            raise SqlRejected(f"table {name} is not one the agent may read")
        real += 1

    # each CTE sees only the configured tables and the CTEs defined before it
    for cte in top.expressions if top is not None else []:
        for table in cte.this.find_all(exp.Table):
            check(table, set(defined))
        defined.add(cte.alias_or_name.lower())
    for table in tree.find_all(exp.Table):
        if table.find_ancestor(exp.CTE) is None:
            check(table, defined)
    if real == 0:
        raise SqlRejected("the query must read at least one configured table or view")

    # rows in one order, so a prompt that shows them repeats (D-054)
    if tree.args.get("order") is None:
        tree = tree.order_by("ALL", dialect="duckdb")
    elif not any(isinstance(s, exp.Star) for s in tree.selects):  # a star hides the count
        ties = [str(i) for i in range(1, len(tree.selects) + 1)]
        keys = [o.sql(dialect="duckdb").upper() for o in tree.args["order"].expressions]
        # guarding its own output changes nothing: ALL or the tie-breakers are already there
        if "ALL" not in keys and keys[-len(ties) :] != ties:
            tree = tree.order_by(*ties, dialect="duckdb")  # appended: only ties reorder
    limit = tree.args.get("limit")
    if limit is not None:
        options = limit.args.get("limit_options")
        value = limit.expression
        if options is not None and options.args.get("percent"):
            raise SqlRejected("a percentage LIMIT is not allowed; give a row count")
        if not (isinstance(value, exp.Literal) and value.is_int):
            raise SqlRejected("LIMIT must be a whole number of rows")
        if int(value.this) <= max_limit:
            return tree.sql(dialect="duckdb")
    return tree.limit(max_limit).sql(dialect="duckdb")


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
