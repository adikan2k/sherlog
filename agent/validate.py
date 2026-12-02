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
from agent.period import Period
from agent.record import CheckResult, Evidence, Investigation
from agent.stats import median

COMPLETENESS_MIN_RATIO = 0.2  # a day with under 20% of its expected rows fails
COMPLETENESS_MIN_EXPECTED = 20  # days expecting fewer rows than this are not judged
UNITS_RATIO = 10.0  # a daily median 10x the usual, or a tenth of it, fails
VALIDATE_LOOKBACK_WEEKS = 4  # "usual" means the four weeks before the alert week
# Time of day (D-030, set from the clean-data backtest): a single day fails above 0.40
# (clean days never exceed 0.34; a lost afternoon is about 0.72), and the pooled week
# fails above 0.10 (clean weeks never exceed 0.083; a +3 h shift from Wednesday is 0.12).
TOD_MAX_TVD_DAY = 0.40
TOD_MAX_TVD_WEEK = 0.10
TOD_MIN_EXPECTED = 20  # days expecting fewer rows than this are not judged
PRECISION_MAX_SHIFT = 0.30  # the share of values with cents moved more than this
PRECISION_MIN_SHARE = 0.20  # judged only for columns that usually have cents


def _days(week: date, period: Period) -> list[date]:
    """The days of the alert's period."""
    return [week + timedelta(days=i) for i in range(period.length.days)]


def _lit(d: date) -> str:
    return f"DATE '{d.isoformat()}'"


def _window(week: date, period: Period) -> tuple[date, date]:
    """From four weeks before the alert's period to the end of it (end exclusive)."""
    return week - timedelta(weeks=VALIDATE_LOOKBACK_WEEKS), week + period.length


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
    days = _days(week, ctx.period)
    bad = pipeline_log_failures(runs, days)
    detail = (
        "every day has a successful run"
        if not bad
        else "; ".join(f"{d}: {runs.get(d.isoformat(), 'no run')}" for d in bad)
    )
    evidence = Evidence(
        label=f"{name}: pipeline runs, {ctx.period.t('runs_of', start=week)} (simulated log)",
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
    start, end = _window(week, ctx.period)
    sql = (
        f"SELECT load_date, COUNT(*) AS n FROM ({pipeline.rows_sql}) "
        f"WHERE load_date >= {_lit(start)} AND load_date < {_lit(end)} "
        f"GROUP BY 1 ORDER BY 1"
    )
    counts = dict(ctx.con.execute(sql).fetchall())
    bad = completeness_failures(counts, _days(week, ctx.period))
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
        f"WHERE load_date >= {_lit(week)} AND load_date < {_lit(week + ctx.period.length)} "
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
    start, end = _window(week, ctx.period)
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


def tvd(shares: dict[int, float], usual: dict[int, float]) -> float:
    """Total variation distance between two spreads over the four blocks: half the sum of
    the share differences. 0 means identical; 1 means no overlap at all."""
    return 0.5 * sum(abs(shares.get(b, 0.0) - usual.get(b, 0.0)) for b in range(4))


def tod_failures(
    shares: dict[int, float],
    usual: dict[int, float],
    rows: int,
    expected_rows: float,
    limit: float = TOD_MAX_TVD_DAY,
) -> bool:
    """True when the rows' spread over the four six-hour blocks is further than `limit`
    from the usual spread. Not judged when too few rows are expected."""
    if rows == 0 or expected_rows < TOD_MIN_EXPECTED:
        return False
    return tvd(shares, usual) > limit


def _check_time_of_day(ctx, name, pipeline, week) -> CheckResult | None:
    if not pipeline.time_column:
        return None
    start, end = _window(week, ctx.period)
    sql = (
        f"SELECT load_date, CAST(hour({pipeline.time_column}) // 6 AS INTEGER) AS block, "
        f"COUNT(*) AS n FROM ({pipeline.rows_sql}) "
        f"WHERE load_date >= {_lit(start)} AND load_date < {_lit(end)} "
        f"GROUP BY 1, 2 ORDER BY 1, 2"
    )
    counts: dict[date, dict[int, int]] = {}
    for day, block, n in ctx.con.execute(sql).fetchall():
        counts.setdefault(day, {})[block] = n

    def shares(day: date) -> dict[int, float]:
        total = sum(counts.get(day, {}).values())
        return {b: n / total for b, n in counts.get(day, {}).items()} if total else {}

    bad, notes, results = [], [], {}
    for day in _days(week, ctx.period):
        prior = [day - timedelta(weeks=k) for k in range(1, VALIDATE_LOOKBACK_WEEKS + 1)]
        prior_shares = [shares(p) for p in prior if shares(p)]
        if not prior_shares:
            continue
        usual = {b: median([s.get(b, 0.0) for s in prior_shares]) for b in range(4)}
        expected_rows = median([sum(counts.get(p, {}).values()) for p in prior])
        rows = sum(counts.get(day, {}).values())
        today = shares(day)
        results[day.isoformat()] = {"shares": today, "usual": usual}
        if tod_failures(today, usual, rows, expected_rows):
            bad.append(day)
            notes.append(f"{day}: rows moved between times of day")

    detail = "; ".join(notes) if notes else "each day's rows fall at the usual times of day"
    if ctx.period.grain == "day":  # the pooled check below is about a week's spread (D-080)
        detail += "; the whole-week time-of-day check does not apply at daily grain"
        return _time_of_day_result(name, pipeline, sql, results, bad, detail)

    # The pooled week against the pooled four weeks before catches a shift that is too
    # small to see on any one day but runs over several days.
    def pooled(days: list[date]) -> tuple[dict[int, float], int]:
        totals = {b: sum(counts.get(d, {}).get(b, 0) for d in days) for b in range(4)}
        n = sum(totals.values())
        return ({b: v / n for b, v in totals.items()} if n else {}), n

    week_shares, week_rows = pooled(_days(week, ctx.period))
    before = [week - timedelta(days=i) for i in range(1, 7 * VALIDATE_LOOKBACK_WEEKS + 1)]
    usual_week, rows_before = pooled(before)
    results["week"] = {"shares": week_shares, "usual": usual_week}
    weekly_rows_expected = rows_before / VALIDATE_LOOKBACK_WEEKS
    if not bad and tod_failures(
        week_shares, usual_week, week_rows, weekly_rows_expected / 7, limit=TOD_MAX_TVD_WEEK
    ):
        bad = [d for d in _days(week, ctx.period) if counts.get(d)]
        notes.append(
            f"the week's rows moved between times of day (distance {tvd(week_shares, usual_week):.2f})"
        )
    detail = "; ".join(notes) if notes else "each day's rows fall at the usual times of day"
    return _time_of_day_result(name, pipeline, sql, results, bad, detail)


def _time_of_day_result(name, pipeline, sql, results, bad, detail) -> CheckResult:
    evidence = Evidence(
        label=f"{name}: rows per six-hour block per day",
        queries=[sql],
        function="agent.validate.tod_failures",
        result=results,
    )
    return _result("time_of_day", name, pipeline, bad, detail, evidence)


def precision_failures(usual: float | None, today: float | None) -> bool:
    """True when the share of values with a fractional part moved more than
    PRECISION_MAX_SHIFT, for a column that usually has cents."""
    if usual is None or today is None or usual < PRECISION_MIN_SHARE:
        return False
    return abs(today - usual) > PRECISION_MAX_SHIFT


def _check_precision(ctx, name, pipeline, week) -> CheckResult | None:
    if not pipeline.numeric_columns:
        return None
    start, end = _window(week, ctx.period)
    queries, notes, bad_days, results = [], [], set(), {}
    for column in pipeline.numeric_columns:
        sql = (
            f"SELECT CASE WHEN load_date < {_lit(week)} THEN NULL ELSE load_date END AS day, "
            f"AVG(CASE WHEN {column} <> floor({column}) THEN 1.0 ELSE 0.0 END) AS with_cents "
            f"FROM ({pipeline.rows_sql}) "
            f"WHERE load_date >= {_lit(start)} AND load_date < {_lit(end)} "
            f"GROUP BY 1 ORDER BY 1 NULLS FIRST"
        )
        queries.append(sql)
        rows = ctx.con.execute(sql).fetchall()
        usual = next((v for d, v in rows if d is None), None)
        daily = {d: v for d, v in rows if d is not None}
        results[column] = {"usual": usual, **{d.isoformat(): v for d, v in daily.items()}}
        failing = [d for d, v in sorted(daily.items()) if precision_failures(usual, v)]
        if failing:
            bad_days.update(failing)
            notes.append(f"{column}: share with cents moved from {usual:.0%} from {failing[0]}")
    detail = "; ".join(notes) if notes else "no numeric column lost or gained its fractions"
    evidence = Evidence(
        label=f"{name}: share of values with a fractional part",
        queries=queries,
        function="agent.validate.precision_failures",
        result=results,
    )
    return _result("precision", name, pipeline, bad_days, detail, evidence)


CHECKS = [
    _check_pipeline_log,
    _check_completeness,
    _check_duplicates,
    _check_units,
    _check_time_of_day,
    _check_precision,
]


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
