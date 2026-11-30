"""Turns a metric's config into SQL and runs it (decision D-016).

Two questions are asked of every metric:
  - what was its value in each week?            -> weekly_series
  - how does one period split across a dimension? -> segment_totals

Both return the numbers together with the SQL that produced them. Dates are
written into the SQL text, so the same text can be run again later to check
the number. The pieces of SQL come from our own config files and the dates are
real date objects, so nothing typed by an outside user reaches the query.
"""

from datetime import date, timedelta

import duckdb
from pydantic import BaseModel

from agent.config import MetricConfig
from agent.record import Evidence

MISSING = "(missing)"  # shown in place of a NULL dimension value


class WeekValue(BaseModel):
    num: float  # the numerator aggregate
    den: float | None  # the denominator aggregate; None unless the metric is a ratio
    value: float | None  # the metric: num, or num / den; None when a ratio has no rows


def week_of(d: date) -> date:
    """The Monday on or before d. Weeks run Monday to Sunday."""
    return d - timedelta(days=d.weekday())


def _where(m: MetricConfig, start: date, end: date) -> str:
    """Rows dated from start up to, but not including, end; plus the metric's own filter."""
    condition = (
        f"{m.date_column} >= DATE '{start.isoformat()}' "
        f"AND {m.date_column} < DATE '{end.isoformat()}'"
    )
    if m.filter:
        condition += f" AND ({m.filter})"
    return condition


def _aggregates(m: MetricConfig) -> str:
    return f"{m.numerator} AS num, {m.denominator or 'NULL'} AS den"


def _value(m: MetricConfig, num: float, den: float | None) -> float | None:
    if m.kind != "ratio":
        return num
    return num / den if den else None


def weekly_series(
    con: duckdb.DuckDBPyConnection, m: MetricConfig, first_week: date, last_week: date
) -> tuple[dict[date, WeekValue], Evidence]:
    """The metric for every week from first_week to last_week, both Mondays, both included."""
    sql = (
        f"SELECT CAST(date_trunc('week', {m.date_column}) AS DATE) AS week_start, {_aggregates(m)} "
        f"FROM {m.source} "
        f"WHERE {_where(m, first_week, last_week + timedelta(days=7))} "
        f"GROUP BY 1 ORDER BY 1"
    )
    found = {week: (num or 0.0, den) for week, num, den in con.execute(sql).fetchall()}

    series = {}
    week = first_week
    while week <= last_week:
        # A week with no rows at all: zero for a count or sum, no value for a ratio.
        num, den = found.get(week, (0.0, 0.0 if m.kind == "ratio" else None))
        series[week] = WeekValue(num=num, den=den, value=_value(m, num, den))
        week += timedelta(days=7)

    evidence = Evidence(
        label=f"weekly {m.name}",
        queries=[sql],
        result={week.isoformat(): v.value for week, v in series.items()},
    )
    return series, evidence


def segment_totals(
    con: duckdb.DuckDBPyConnection, m: MetricConfig, dimension: str, start: date, end: date
) -> tuple[dict[str, tuple[float, float | None]], Evidence]:
    """Numerator and denominator per segment of one dimension, for rows dated start <= d < end."""
    if dimension not in m.dimensions:
        raise ValueError(f"metric {m.name} cannot be cut by {dimension}; allowed: {m.dimensions}")
    sql = (
        f"SELECT COALESCE(CAST({dimension} AS VARCHAR), '{MISSING}') AS segment, {_aggregates(m)} "
        f"FROM {m.source} "
        f"WHERE {_where(m, start, end)} "
        f"GROUP BY 1 ORDER BY 1"
    )
    segments = {segment: (num or 0.0, den) for segment, num, den in con.execute(sql).fetchall()}
    evidence = Evidence(
        label=f"{m.name} by {dimension}, {start.isoformat()} to {end.isoformat()}",
        queries=[sql],
        result={segment: list(pair) for segment, pair in segments.items()},
    )
    return segments, evidence
