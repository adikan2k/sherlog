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

from agent.config import MetricConfig, resolve
from agent.period import WEEKLY, Period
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


def bucket(m: MetricConfig, period: Period) -> str:
    """The SELECT expression naming the period a row falls in by its first day."""
    return f"CAST(date_trunc('{period.trunc}', {m.date_column}) AS DATE) AS week_start"


def periods_where(m: MetricConfig, first: date, last: date, period: Period) -> str:
    """Rows of the periods from first to last. Daily periods are one weekday, seven days
    apart, so the days between are not read."""
    condition = _where(m, first, last + period.length)
    if period.grain == "day":
        condition += f" AND isodow({m.date_column}) = {first.isoweekday()}"
    return condition


def _week_query(m: MetricConfig, first_week: date, last_week: date, period: Period = WEEKLY) -> str:
    return (
        f"SELECT {bucket(m, period)}, {_aggregates(m)} "
        f"FROM {m.source} "
        f"WHERE {periods_where(m, first_week, last_week, period)} "
        f"GROUP BY 1 ORDER BY 1"
    )


def weekly_series(
    con: duckdb.DuckDBPyConnection,
    m: MetricConfig,
    first_week: date,
    last_week: date,
    period: Period = WEEKLY,
) -> tuple[dict[date, WeekValue], Evidence]:
    """The metric for every week from first_week to last_week, both Mondays, both included;
    for daily data, for the same weekday from first_week to last_week (D-080).

    Each period uses the definition in force on its first day (D-027): one query per run of
    consecutive periods that share a version.
    """
    weeks = []
    week = first_week
    while week <= last_week:
        weeks.append(week)
        week += period.step

    runs: list[tuple[MetricConfig, list[date]]] = []
    for week in weeks:
        defined = resolve(m, week)
        if runs and runs[-1][0].version == defined.version:
            runs[-1][1].append(week)
        else:
            runs.append((defined, [week]))

    series, queries, versions = {}, [], {}
    for defined, run_weeks in runs:
        sql = _week_query(defined, run_weeks[0], run_weeks[-1], period)
        queries.append(sql)
        found = {w: (num or 0.0, den) for w, num, den in con.execute(sql).fetchall()}
        for week in run_weeks:
            # A week with no rows at all: zero for a count or sum, no value for a ratio.
            num, den = found.get(week, (0.0, 0.0 if m.kind == "ratio" else None))
            series[week] = WeekValue(num=num, den=den, value=_value(m, num, den))
            versions[week.isoformat()] = defined.version

    result = {week.isoformat(): v.value for week, v in series.items()}
    if m.versions:
        result["versions"] = versions
    evidence = Evidence(label=f"{period.t('series')} {m.name}", queries=queries, result=result)
    return series, evidence


def weekly_segments(
    con: duckdb.DuckDBPyConnection,
    m: MetricConfig,
    dimension: str,
    first_week: date,
    last_week: date,
    period: Period = WEEKLY,
) -> tuple[dict[str, dict[date, WeekValue]], Evidence]:
    """Every segment's weekly value from first_week to last_week (version-aware, D-027).
    A week a segment has no rows in is 0 for a count or sum and None for a ratio."""
    if dimension not in m.dimensions:
        raise ValueError(f"metric {m.name} cannot be cut by {dimension}; allowed: {m.dimensions}")
    weeks = []
    week = first_week
    while week <= last_week:
        weeks.append(week)
        week += period.step
    runs: list[tuple[MetricConfig, list[date]]] = []
    for week in weeks:
        defined = resolve(m, week)
        if runs and runs[-1][0].version == defined.version:
            runs[-1][1].append(week)
        else:
            runs.append((defined, [week]))

    found: dict[str, dict[date, tuple[float, float | None]]] = {}
    queries = []
    for defined, run_weeks in runs:
        sql = (
            f"SELECT {bucket(defined, period)}, "
            f"COALESCE(CAST({dimension} AS VARCHAR), '{MISSING}') AS segment, "
            f"{_aggregates(defined)} FROM {defined.source} "
            f"WHERE {periods_where(defined, run_weeks[0], run_weeks[-1], period)} "
            f"GROUP BY 1, 2 ORDER BY 1, 2"
        )
        queries.append(sql)
        for w, segment, num, den in con.execute(sql).fetchall():
            found.setdefault(segment, {})[w] = (num or 0.0, den)

    series = {}
    for segment, by_week in found.items():
        series[segment] = {}
        for week in weeks:
            num, den = by_week.get(week, (0.0, 0.0 if m.kind == "ratio" else None))
            series[segment][week] = WeekValue(num=num, den=den, value=_value(m, num, den))
    evidence = Evidence(label=f"{period.t('series')} {m.name} by {dimension}", queries=queries)
    return series, evidence


def segment_totals(
    con: duckdb.DuckDBPyConnection, m: MetricConfig, dimension: str, start: date, end: date
) -> tuple[dict[str, tuple[float, float | None]], Evidence]:
    """Numerator and denominator per segment of one dimension, for rows dated start <= d < end."""
    if dimension not in m.dimensions:
        raise ValueError(f"metric {m.name} cannot be cut by {dimension}; allowed: {m.dimensions}")
    m = resolve(m, start)  # the definition in force when the period starts (D-027)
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
