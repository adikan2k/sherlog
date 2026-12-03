"""The template contract and the helpers templates share (decision D-022).

A template has three functions:
  draw(env)                         -> (alert, params)  pick a case at random, from a seed
  apply(con, alert, params, env)    -> Applied          make the change to a copy of the data
  verify(case_con, base_con, ...)   -> bool             prove the change is really there
"""

import random
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Literal

import duckdb
from pydantic import BaseModel

from agent.config import DatasetConfig, MetricConfig
from agent.metrics import MISSING, weekly_series
from agent.period import Period
from agent.record import Alert
from agent.stats import BASELINE_WEEKS, HISTORY_MIN
from evals.recipes import EvalConfig, FactConfig, Labels, WherePair


class DrawError(ValueError):
    """This draw cannot make a case (for example, no segment big enough). Draw again."""


class Applied(BaseModel):
    labels: Labels
    extra_changes: list[dict] = []  # change-log entries the case adds
    pipeline_edits: list[dict] = []  # edits to the generated pipeline log
    # changes to the case's own config (D-028): {"metrics": {name: {"versions": [...]}},
    #                                          "dashboards": {metric: sql_text}}
    config_patch: dict = {}


@dataclass
class DrawEnv:
    config: DatasetConfig
    eval_config: EvalConfig
    owners: dict
    base_con: duckdb.DuckDBPyConnection  # the untouched data, read-only
    rng: random.Random
    weeks: Callable[[str], list[date]]  # metric name -> weeks a case may be planted in


@dataclass(frozen=True)
class Template:
    name: str
    # The generator's extra self-check on a built case (decision D-025):
    #   "material"        the planted change moved the week at least 10%, and the built
    #                     week is at least 10% off its own 4-week baseline (generate.py)
    #   "no_real_change"  the baseline stage still says the week is quiet
    #   None              verify() alone (data bugs, whose job is to trip a data check;
    #                     "nothing happened", whose week is already chosen quiet)
    # It never asks whether B1's band notices the change: that is B1's result to be scored.
    expect: Literal["material", "no_real_change"] | None
    draw: Callable[[DrawEnv], tuple[Alert, dict]]
    apply: Callable[..., Applied]
    verify: Callable[..., bool]
    # An extra self-check on the built case with a full run context (D-086), for checks
    # that need the agent's own tests (put it back, the scan): check(ctx, alert, params).
    check: Callable[..., bool] | None = None


def simple_weeks(config: DatasetConfig, eval_config: EvalConfig) -> list[date]:
    """Weeks (or days, D-080) with room for a baseline and history, and outside every
    excluded window."""
    period = Period(config.grain)
    first = config.data_start + timedelta(weeks=BASELINE_WEEKS + HISTORY_MIN)
    return [
        p for p in period.walk(first, config.data_end) if eval_config.excluded(p, period) is None
    ]


def _lit(d: date) -> str:
    return f"DATE '{d.isoformat()}'"


def segment_condition(dimension: str) -> str:
    """SQL matching one segment of a dimension, the same way metrics.segment_totals names it."""
    return f"COALESCE(CAST({dimension} AS VARCHAR), '{MISSING}') = ?"


def fact_keys(
    con: duckdb.DuckDBPyConnection,
    metric: MetricConfig,
    facts: FactConfig,
    week: date,
    segments: dict[str, str],
    equals: dict[str, object] | None = None,
) -> list[tuple]:
    """The keys of the facts the metric counts in that week, within the given segments, sorted.

    equals adds plain column = value conditions (used to keep a rate steady by stratum).
    """
    keys = ", ".join(facts.key)
    conditions = [
        f"{metric.date_column} >= {_lit(week)}",
        f"{metric.date_column} < {_lit(week + timedelta(days=7))}",
    ]
    if metric.filter:
        conditions.append(f"({metric.filter})")
    conditions += [segment_condition(dimension) for dimension in segments]
    conditions += [f"{column} = ?" for column in (equals or {})]
    sql = (
        f"SELECT DISTINCT {keys} FROM {metric.source} "
        f"WHERE {' AND '.join(conditions)} ORDER BY {keys}"
    )
    return con.execute(sql, [*segments.values(), *(equals or {}).values()]).fetchall()


def pipeline_rows(con, config: DatasetConfig, pipeline: str, first: date, last: date) -> str:
    """SQL selecting the primary keys of a pipeline's rows loaded from first to last, inclusive."""
    p = config.pipelines[pipeline]
    key = ", ".join(config.tables[p.table].primary_key)
    return (
        f"SELECT {key} FROM ({p.rows_sql}) "
        f"WHERE load_date >= {_lit(first)} AND load_date <= {_lit(last)}"
    )


def count_loaded(con, config: DatasetConfig, pipeline: str, day: date) -> int:
    p = config.pipelines[pipeline]
    return con.execute(
        f"SELECT COUNT(*) FROM ({p.rows_sql}) WHERE load_date = {_lit(day)}"
    ).fetchone()[0]


def change_entry(env, day: date, kind: str, obj: str, summary: str, team: str) -> dict:
    """A planted change-log entry. build_context renumbers every entry by date, so the id
    given here is only a placeholder and the planted entry looks like any other."""
    return {
        "id": "planted",
        "date": day.isoformat(),
        "kind": kind,
        "object": obj,
        "summary": summary,
        "team": team,
        "simulated": True,
    }


def same_outside_week(case_con, base_con, metric: MetricConfig, week: date) -> bool:
    """True when the metric is identical in the 8 weeks either side of the alert week."""

    first, last = week - timedelta(weeks=8), week + timedelta(weeks=8)
    base, _ = weekly_series(base_con, metric, first, last)
    case, _ = weekly_series(case_con, metric, first, last)
    return all(base[w].num == case[w].num for w in base if w != week)


def remove_facts(
    con: duckdb.DuckDBPyConnection,
    metric: MetricConfig,
    facts: FactConfig,
    keys: list[tuple],
    planted: set[str],
) -> list[WherePair]:
    """Delete the given facts from every cascade table. Returns the correlated segments.

    A correlated segment is, for each dimension not planted, the segment holding the
    most removed facts, if it holds at least half of them. It moved only because it
    overlaps the planted segment.
    """
    key = ", ".join(facts.key)
    con.execute(
        f"CREATE OR REPLACE TEMP TABLE _removed AS SELECT {key} FROM {metric.source} LIMIT 0"
    )
    placeholders = ", ".join("?" for _ in facts.key)
    con.executemany(f"INSERT INTO _removed VALUES ({placeholders})", [list(k) for k in keys])

    correlated = []
    for dimension in metric.dimensions:
        if dimension in planted or not keys:
            continue
        rows = con.execute(
            f"SELECT COALESCE(CAST({dimension} AS VARCHAR), '{MISSING}') AS segment, "
            f"COUNT(DISTINCT ({key})) AS n "
            f"FROM {metric.source} JOIN _removed USING ({key}) "
            f"GROUP BY 1 ORDER BY n DESC, segment LIMIT 1"
        ).fetchall()
        if rows and rows[0][1] * 2 >= len(keys):
            correlated.append(WherePair(dimension=dimension, segment=rows[0][0]))

    for table in facts.cascade:
        con.execute(f"DELETE FROM {table} WHERE ({key}) IN (SELECT {key} FROM _removed)")
    for rule in facts.orphans:
        con.execute(
            f"DELETE FROM {rule.table} WHERE {rule.key} NOT IN "
            f"(SELECT {rule.key} FROM {rule.parent} WHERE {rule.key} IS NOT NULL)"
        )
    con.execute("DROP TABLE _removed")
    return correlated
