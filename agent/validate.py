"""Stage 3: is the data healthy? (decision D-018)

Four checks on the pipelines that load the tables a metric depends on, for the
alert week, in this order:

  pipeline_log   every day has a run, and every run succeeded
  completeness   no day is empty or nearly empty, against the same weekday before
  duplicates     no primary-key value was loaded twice
  units          no numeric column's daily median jumped 10x up or down

A failed check is direct evidence that the number is wrong. None of the checks
looks at the change log, so they still work when a change was never written down.
"""

import json
from datetime import date, timedelta

from agent.config import PipelineConfig
from agent.context import RunContext
from agent.record import CheckResult, Evidence, Investigation
from agent.stats import median

COMPLETENESS_MIN_RATIO = 0.2  # a day with under 20% of its expected rows fails
COMPLETENESS_MIN_EXPECTED = 20  # days expecting fewer rows than this are not judged
UNITS_RATIO = 10.0  # a daily median 10x the usual, or a tenth of it, fails
VALIDATE_LOOKBACK_WEEKS = 4  # "usual" means the four weeks before the alert week


def _days(week: date) -> list[date]:
    return [week + timedelta(days=i) for i in range(7)]


def _lit(d: date) -> str:
    return f"DATE '{d.isoformat()}'"


def _window(week: date) -> tuple[date, date]:
    """From four weeks before the alert week to the end of it (end exclusive)."""
    return week - timedelta(weeks=VALIDATE_LOOKBACK_WEEKS), week + timedelta(days=7)


def _pipelines(ctx: RunContext, metric_name: str) -> list[tuple[str, PipelineConfig]]:
    """The pipelines that load a table the metric depends on, in config order."""
    depends_on = ctx.config.metrics[metric_name].depends_on
    return [(name, p) for name, p in ctx.config.pipelines.items() if p.table in depends_on]


def _result(check, name, pipeline, bad_days, detail, evidence) -> CheckResult:
    return CheckResult(
        check=check,
        passed=not bad_days,
        table=pipeline.table,
        pipeline=name,
        dates=sorted(bad_days),
        detail=detail,
        evidence=evidence,
    )


def pipeline_log_failures(runs: dict[str, str], days: list[date]) -> list[date]:
    """Days with no run, or whose run did not succeed. runs maps ISO date -> status."""
    return [d for d in days if runs.get(d.isoformat()) != "success"]


def _check_pipeline_log(ctx, name, pipeline, week) -> CheckResult | None:
    path = ctx.context_dir / "pipeline_runs.jsonl"
    if not path.is_file():
        return None
    runs = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if line:
            run = json.loads(line)
            if run["pipeline"] == name:
                runs[run["run_date"]] = run["status"]
    days = _days(week)
    bad = pipeline_log_failures(runs, days)
    detail = (
        "every day has a successful run"
        if not bad
        else "; ".join(f"{d}: {runs.get(d.isoformat(), 'no run')}" for d in bad)
    )
    evidence = Evidence(
        label=f"{name}: pipeline runs, week of {week} (simulated log)",
        queries=[],
        function="agent.validate.pipeline_log_failures",
        result={d.isoformat(): runs.get(d.isoformat()) for d in days},
    )
    return _result("pipeline_log", name, pipeline, bad, detail, evidence)


def completeness_failures(
    counts: dict[date, int], days: list[date]
) -> list[tuple[date, int, float]]:
    """(day, rows, expected) for each day well below the same weekday in the 4 weeks before."""
    bad = []
    for d in days:
        before = [
            counts.get(d - timedelta(weeks=k), 0) for k in range(1, VALIDATE_LOOKBACK_WEEKS + 1)
        ]
        expected = median(before)
        rows = counts.get(d, 0)
        if expected >= COMPLETENESS_MIN_EXPECTED and rows < COMPLETENESS_MIN_RATIO * expected:
            bad.append((d, rows, expected))
    return bad


def _check_completeness(ctx, name, pipeline, week) -> CheckResult:
    start, end = _window(week)
    sql = (
        f"SELECT load_date, COUNT(*) AS n FROM ({pipeline.rows_sql}) "
        f"WHERE load_date >= {_lit(start)} AND load_date < {_lit(end)} "
        f"GROUP BY 1 ORDER BY 1"
    )
    counts = dict(ctx.con.execute(sql).fetchall())
    bad = completeness_failures(counts, _days(week))
    detail = (
        "no day is far below its usual row count"
        if not bad
        else "; ".join(f"{d}: {rows} rows, expected about {exp:g}" for d, rows, exp in bad)
    )
    evidence = Evidence(
        label=f"{name}: rows loaded per day",
        queries=[sql],
        function="agent.validate.completeness_failures",
        result={d.isoformat(): n for d, n in counts.items()},
    )
    return _result("completeness", name, pipeline, [d for d, _, _ in bad], detail, evidence)


def _check_duplicates(ctx, name, pipeline, week) -> CheckResult | None:
    key_columns = ctx.config.tables[pipeline.table].primary_key
    if not key_columns:
        return None
    key = ", ".join(key_columns)
    sql = (
        f"SELECT load_date, COUNT(*) AS repeated_keys FROM ("
        f"SELECT {key}, MIN(load_date) AS load_date FROM ({pipeline.rows_sql}) "
        f"WHERE load_date >= {_lit(week)} AND load_date < {_lit(week + timedelta(days=7))} "
        f"GROUP BY {key} HAVING COUNT(*) > 1"
        f") GROUP BY 1 ORDER BY 1"
    )
    repeats = dict(ctx.con.execute(sql).fetchall())
    detail = (
        f"every ({key}) value is unique"
        if not repeats
        else "; ".join(f"{d}: {n} ({key}) values appear more than once" for d, n in repeats.items())
    )
    evidence = Evidence(
        label=f"{name}: repeated primary-key values",
        queries=[sql],
        result={d.isoformat(): n for d, n in repeats.items()},
    )
    return _result("duplicates", name, pipeline, list(repeats), detail, evidence)


def units_failures(usual: float | None, daily: dict[date, float]) -> list[tuple[date, float]]:
    """(day, ratio to usual) for each day whose median is UNITS_RATIO times off the usual."""
    if not usual:
        return []
    bad = []
    for d, value in sorted(daily.items()):
        ratio = value / usual
        if ratio >= UNITS_RATIO or ratio <= 1 / UNITS_RATIO:
            bad.append((d, ratio))
    return bad


def _check_units(ctx, name, pipeline, week) -> CheckResult | None:
    if not pipeline.numeric_columns:
        return None
    start, end = _window(week)
    queries, notes, bad_days, results = [], [], set(), {}
    for column in pipeline.numeric_columns:
        # One query: the NULL group is the four weeks before; each alert-week day is its own group.
        sql = (
            f"SELECT CASE WHEN load_date < {_lit(week)} THEN NULL ELSE load_date END AS day, "
            f"quantile_cont({column}, 0.5) AS median_value FROM ({pipeline.rows_sql}) "
            f"WHERE load_date >= {_lit(start)} AND load_date < {_lit(end)} "
            f"GROUP BY 1 ORDER BY 1 NULLS FIRST"
        )
        queries.append(sql)
        rows = ctx.con.execute(sql).fetchall()
        usual = next((v for d, v in rows if d is None), None)
        daily = {d: v for d, v in rows if d is not None and v is not None}
        bad = units_failures(usual, daily)
        results[column] = {"usual": usual, **{d.isoformat(): v for d, v in daily.items()}}
        if bad:
            bad_days.update(d for d, _ in bad)
            notes.append(f"{column}: median {bad[0][1]:g}x the usual from {bad[0][0]}")
    detail = "; ".join(notes) if notes else "no numeric column changed scale"
    evidence = Evidence(
        label=f"{name}: daily median of numeric columns",
        queries=queries,
        function="agent.validate.units_failures",
        result=results,
    )
    return _result("units", name, pipeline, bad_days, detail, evidence)


CHECKS = [_check_pipeline_log, _check_completeness, _check_duplicates, _check_units]


def validate_stage(inv: Investigation, ctx: RunContext) -> Investigation:
    week = inv.alert.week_start
    pipelines = _pipelines(ctx, inv.alert.metric)
    checks = []
    for run_check in CHECKS:
        for name, pipeline in pipelines:
            result = run_check(ctx, name, pipeline, week)
            if result is not None:
                checks.append(result)
    return inv.model_copy(update={"checks": checks})
