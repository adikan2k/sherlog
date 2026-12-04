"""Which columns of a metric's view may be scanned (D-091): code profiles every column and
keeps a shortlist; the model may then pick from it, but never outside it.

A column is profiled over the metric's own rows (its filter applied) in the periods before
the alert, never the alert period itself, so a planted change cannot add or remove one. It
leaves the shortlist, with the reason, when it is:
  metric           the metric's date column, or a column of its numerator, denominator or
                   filter (cutting a number by its own parts says nothing)
  mostly empty     empty in at least MAX_EMPTY of rows
  constant         one value
  nearly constant  one value on at least DETERMINES of rows (else every finer column would
                   "roll up" into it: final review I1)
  identifier       nearly one value per row
  too many values  more than MAX_DISTINCT values
  rolls up into X  it determines X on DETERMINES of rows and has at least as many values
                   (a finer column, or a near-copy later in the view): only the coarser stays
"""

from __future__ import annotations

from datetime import date

import sqlglot
from pydantic import BaseModel
from sqlglot import exp

from agent.config import MetricConfig
from agent.period import Period

MAX_DISTINCT = 100  # keeps Olist's 71 categories; drops zip codes, cities and ids
MAX_EMPTY = 0.5
DETERMINES = 0.99
IDENTIFIER_SHARE = 0.9  # distinct values per row at or above this: an identifier
EXAMPLES = 5


class ColumnProfile(BaseModel):
    name: str
    distinct: int
    empty: float  # share of rows where it is empty
    examples: list[str]  # the most common values, then by name
    dropped: str | None = None  # why it is off the shortlist; None when kept


def _q(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


def metric_columns(metric: MetricConfig) -> set[str]:
    """The columns the metric is built from: its date column and every column its numerator,
    denominator or filter reads."""
    out = {metric.date_column}
    for expr in (metric.numerator, metric.denominator, metric.filter):
        if expr:
            out |= {c.name for c in sqlglot.parse_one(expr, read="duckdb").find_all(exp.Column)}
    return out


def _where(metric: MetricConfig) -> str:
    filt = f" AND ({metric.filter})" if metric.filter else ""
    return f"{_q(metric.date_column)} >= ? AND {_q(metric.date_column)} < ?{filt}"


def _determines(con, metric, a: str, b: str, window: tuple, rows: int) -> bool:
    """`a` determines `b` on at least DETERMINES of rows: for each value of `a`, the most
    common value of `b` covers that share of all rows."""
    (held,) = con.execute(
        f"SELECT COALESCE(SUM(m), 0) FROM (SELECT MAX(n) AS m FROM ("
        f"SELECT {_q(a)} AS a, {_q(b)} AS b, COUNT(*) AS n FROM {_q(metric.source)} "
        f"WHERE {_where(metric)} GROUP BY 1, 2) GROUP BY a)",
        window,
    ).fetchone()
    return rows > 0 and held / rows >= DETERMINES


def profile_columns(con, metric: MetricConfig, week: date, period: Period) -> list[ColumnProfile]:
    """Every column of the metric's view, in view order, measured over the periods before
    `week`, each with the reason it is off the shortlist (None when kept)."""
    window = (week - period.history, week)
    names = [r[0] for r in con.execute(f"DESCRIBE {_q(metric.source)}").fetchall()]
    own = metric_columns(metric)
    (rows,) = con.execute(
        f"SELECT COUNT(*) FROM {_q(metric.source)} WHERE {_where(metric)}", window
    ).fetchone()
    out: list[ColumnProfile] = []
    for name in names:
        empty, distinct = con.execute(
            f"SELECT COUNT(*) FILTER (WHERE {_q(name)} IS NULL), COUNT(DISTINCT {_q(name)}) "
            f"FROM {_q(metric.source)} WHERE {_where(metric)}",
            window,
        ).fetchone()
        common = con.execute(
            f"SELECT CAST({_q(name)} AS VARCHAR) AS v, COUNT(*) AS n "
            f"FROM {_q(metric.source)} WHERE {_where(metric)} AND {_q(name)} IS NOT NULL "
            f"GROUP BY 1 ORDER BY n DESC, v LIMIT {EXAMPLES}",
            window,
        ).fetchall()
        examples = [str(v) for v, _ in common]
        top = common[0][1] / rows if common and rows else 0.0
        share = empty / rows if rows else 1.0
        filled = rows - empty
        if name in own:
            dropped = "metric"
        elif share >= MAX_EMPTY:
            dropped = "mostly empty"
        elif distinct < 2:
            dropped = "constant"
        elif top >= DETERMINES:
            dropped = "nearly constant"
        elif filled and distinct >= IDENTIFIER_SHARE * filled:
            dropped = "identifier"
        elif distinct > MAX_DISTINCT:
            dropped = "too many values"
        else:
            dropped = None
        out.append(
            ColumnProfile(
                name=name, distinct=distinct, empty=share, examples=examples, dropped=dropped
            )
        )
    kept = [p for p in out if p.dropped is None]
    for i, finer in enumerate(kept):
        for coarser in kept:
            if coarser is finer or coarser.dropped is not None:
                continue
            later = kept.index(coarser) < i
            if (
                finer.distinct > coarser.distinct or (finer.distinct == coarser.distinct and later)
            ) and _determines(con, metric, finer.name, coarser.name, window, rows):
                finer.dropped = f"rolls up into {coarser.name}"
                break
    return out


def shortlist(con, metric: MetricConfig, week: date, period: Period) -> list[ColumnProfile]:
    """The columns that may be scanned, in view order."""
    return [p for p in profile_columns(con, metric, week, period) if p.dropped is None]
