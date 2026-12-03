"""The agent's tools (decision D-034). The model asks; code answers with numbers.

Each tool reuses a stage or metrics function, returns a small summary for the model,
and stores its evidence on the record under a new id ("ev-1", "ev-2", ...). The
evidence keeps every query and the raw rows each returned, so the adjudicator can run
the queries again and check that every cited number still comes out the same.
`run_sql` is the fenced fallback: one guarded SELECT, used only when no tool fits.
A bad request (unknown tool, wrong arguments, a rejected query) comes back as an error
message for the model, never as a crash.
"""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal

import duckdb
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from pydantic_core import to_jsonable_python

from agent.adtributor import RatioCell, explained_shares, ratio_parts
from agent.attribute import segment_cells
from agent.baseline import judge_week
from agent.changes import load_changelog
from agent.config import resolve
from agent.context import RunContext
from agent.guard import SqlRejected, allowed_tables, run_guarded
from agent.metrics import (
    MISSING,
    _aggregates,
    _value,
    _where,
    weekly_segments,
)
from agent.period import PERIOD_TEXT, REACH, WEEKLY, Period
from agent.reconcile import dashboard_series, reconcile_stage
from agent.record import Evidence, Investigation, Pair, ToolCall
from agent.restore import restore
from agent.retrieve import search
from agent.scan import SCAN_BAND_K
from agent.stats import BASELINE_WEEKS, median
from agent.validate import CHECKS

MAX_SUMMARY_ROWS = 50


def segment_filter(dimension: str) -> str:
    """SQL matching one segment, named the way metrics.segment_totals names it."""
    return f"COALESCE(CAST({dimension} AS VARCHAR), '{MISSING}') = ?"


def _jsonable(value):
    """A database value as the saved record will hold it: the same conversion pydantic
    applies when the record is written, so a re-run compares like with like (review I6)."""
    if isinstance(value, Decimal):
        return float(value)
    return to_jsonable_python(value)


def capture(con, queries: list[str]) -> list[list[list]]:
    """The raw rows of each query, in a JSON-safe form, for storing and re-checking."""
    return [[[_jsonable(v) for v in row] for row in con.execute(q).fetchall()] for q in queries]


class _Args(BaseModel):
    model_config = ConfigDict(extra="forbid")


class SegmentArgs(_Args):
    dimension: str
    segment: str


class CompareArgs(SegmentArgs):
    weeks: list[date] = Field(min_length=1, max_length=8)


class TimingArgs(_Args):
    dimension: str | None = None
    segment: str | None = None


class DimensionArgs(_Args):
    dimension: str


class TableArgs(_Args):
    table: str


class NoArgs(_Args):
    pass


class ChangelogArgs(_Args):
    object: str | None = None
    days: int = Field(default=14, ge=1, le=60)


class SqlArgs(_Args):
    select: str


class SearchArgs(_Args):
    query: str


class PairArg(_Args):
    dimension: str
    segment: str


class PairsArgs(_Args):
    pairs: list[PairArg] = Field(min_length=1, max_length=3)


class ToolError(ValueError):
    """The request was understood but cannot be answered (an unknown segment, say)."""


@dataclass(frozen=True)
class Tool:
    name: str
    description: str
    args_model: type[BaseModel]
    run: Callable  # (inv, ctx, args) -> (summary, Evidence)

    def describe(self, period: Period) -> str:
        """What the model is told the tool does: in the period's words where they differ."""
        return PERIOD_TEXT[period.grain].get(f"tool_{self.name}", self.description)


def _metric(inv, ctx):
    return ctx.config.metrics[inv.alert.metric]


def _segment_history(inv, ctx, a: SegmentArgs):
    m, week = _metric(inv, ctx), inv.alert.week_start
    first = week - ctx.period.history
    segments, ev = weekly_segments(ctx.con, m, a.dimension, first, week, ctx.period)
    if a.segment not in segments:
        raise ToolError(f"{a.dimension} has no segment {a.segment}")
    values = {w: v.value for w, v in segments[a.segment].items()}
    r = judge_week(
        values,
        week,
        m.change_as,
        ctx.config.data_start,
        k=ctx.config.scan_band_k or SCAN_BAND_K,
        period=ctx.period,
        skip=ctx.skip_weeks,
    )
    recent = sorted(values)[-8:]
    summary = {
        "weeks": {w.isoformat(): values[w] for w in recent},
        "status": r.status,
        "value": r.value,
        "baseline": r.baseline,
        "change": r.change,
        "low": r.low,
        "high": r.high,
        "distance": r.distance,
    }
    return summary, Evidence(
        label=f"{a.dimension} = {a.segment}: {ctx.period.t('series')} {m.name} against its own band",
        queries=ev.queries,
        function="agent.baseline.judge_week",
    )


def _compare_weeks(inv, ctx, a: CompareArgs):
    m = _metric(inv, ctx)
    weeks = sorted({ctx.period.start(w) for w in a.weeks})
    weekday = inv.alert.week_start.weekday()  # a day is compared with its own weekday (D-080)
    if other := [w for w in weeks if w.weekday() != weekday]:
        raise ToolError(f"{other[0]} is not a {inv.alert.week_start:%A}, the alert's weekday")
    segments, ev = weekly_segments(ctx.con, m, a.dimension, weeks[0], weeks[-1], ctx.period)
    if a.segment not in segments:
        raise ToolError(f"{a.dimension} has no segment {a.segment}")
    series = segments[a.segment]
    summary = {"values": {w.isoformat(): series[w].value for w in weeks}}
    return summary, Evidence(
        label=f"{a.dimension} = {a.segment}: {ctx.period.t('chosen')}", queries=ev.queries
    )


def _timing(inv, ctx, a: TimingArgs):
    week = inv.alert.week_start
    m = resolve(_metric(inv, ctx), week)
    period = ctx.period
    if period.grain == "week":  # the week's own days, against the four weeks before
        watched = [week + timedelta(days=i) for i in range(7)]
        start = week - timedelta(weeks=BASELINE_WEEKS)
    else:  # the alert day and the six before it, so a start up to a week back still shows
        watched = [week - timedelta(days=i) for i in range(6, -1, -1)]
        start = watched[0] - timedelta(weeks=REACH)
    end = week + period.length
    where = _where(m, start, end)
    params = []
    if a.dimension and a.segment is not None:
        where += f" AND {segment_filter(a.dimension)}"
        params = [a.segment]
    sql = (
        f"SELECT CAST({m.date_column} AS DATE) AS day, {_aggregates(m)} FROM {m.source} "
        f"WHERE {where} GROUP BY 1 ORDER BY 1"
    )
    if params:  # inline the segment so the stored query re-runs as written
        sql = sql.replace("?", "'" + a.segment.replace("'", "''") + "'")
    found = {d: _value(m, num or 0.0, den) for d, num, den in ctx.con.execute(sql).fetchall()}
    days, first_low = {}, None
    for day in watched:
        before = [found.get(d) for d in period.comparable(day, skip=ctx.skip_weeks) or []]
        before = [v for v in before if v is not None]
        usual = median(before) if before else None
        value = found.get(day, 0.0 if m.kind != "ratio" else None)
        days[day.isoformat()] = {"value": value, "usual": usual}
        if first_low is None and usual and value is not None and value < 0.8 * usual:
            first_low = day.isoformat()
    if period.grain == "day":
        summary = _daily_start(inv, days)
    else:
        summary = {"days": days, "first_low_day": first_low}
    return summary, Evidence(label=f"{m.name}: {ctx.period.t('daily_values')}", queries=[sql])


def _daily_start(inv, days: dict[str, dict]) -> dict:
    """The first day of the unbroken run of moved days that ends on the alert day (D-082).
    A fall moves below 0.8 of usual and keeps the key first_low_day, so its result reads as
    before; a rise moves above 1.25 of usual and is reported as first_high_day."""
    rise = inv.baseline is not None and (inv.baseline.change or 0) > 0

    def moved(d: dict) -> bool:
        usual, value = d["usual"], d["value"]
        if not usual or value is None:
            return False
        return value > 1.25 * usual if rise else value < 0.8 * usual

    start = None
    for day in reversed(list(days)):  # back from the alert day while each day moved
        if not moved(days[day]):
            break
        start = day
    return {"days": days, ("first_high_day" if rise else "first_low_day"): start}


def _mix_within(inv, ctx, a: DimensionArgs):
    m, week = _metric(inv, ctx), inv.alert.week_start
    found = segment_cells(ctx, m, a.dimension, week)
    if found is None:
        raise ToolError("too little history: fewer than four usable days to compare with")
    both, queries = found
    if m.kind == "ratio":
        cells = {n: RatioCell(b[0], b[1] or 0.0, v[0], v[1] or 0.0) for n, (b, v) in both.items()}
        parts = ratio_parts(cells)
        segments = {n: {"within": w, "mix": x} for n, (w, x) in parts.items()}
    else:
        pairs = {n: (b[0] / BASELINE_WEEKS, v[0]) for n, (b, v) in both.items()}
        segments = {n: {"explained_share": s} for n, s in explained_shares(pairs).items()}
    return {"dimension": a.dimension, "segments": segments}, Evidence(
        label=f"{a.dimension}: how each segment moved the {m.name}",
        queries=queries,
        function="agent.adtributor.ratio_parts"
        if m.kind == "ratio"
        else "agent.adtributor.explained_shares",
    )


def _data_checks(inv, ctx, a: TableArgs):
    week = inv.alert.week_start
    pipelines = [(n, p) for n, p in ctx.config.pipelines.items() if p.table == a.table]
    if not pipelines:
        raise ToolError(f"no pipeline loads a table called {a.table}")
    results = []
    for check in CHECKS:
        for name, pipeline in pipelines:
            r = check(ctx, name, pipeline, week)
            if r is not None:
                results.append(r)
    summary = {
        "checks": [
            {
                "check": r.check,
                "pipeline": r.pipeline,
                "passed": r.passed,
                "dates": [d.isoformat() for d in r.dates],
                "detail": r.detail,
            }
            for r in results
        ]
    }
    queries = [q for r in results for q in r.evidence.queries]
    return summary, Evidence(label=f"{a.table}: data checks", queries=queries)


def _reconcile(inv, ctx, a: NoArgs):
    r = reconcile_stage(inv, ctx).reconcile
    if r is None:
        raise ToolError("this metric has no dashboard to reconcile")
    summary = {
        "dashboard": r.dashboard,
        "gap_alert": r.gap_alert,
        "max_gap_before": r.max_gap_before,
        "mismatch": r.mismatch,
    }
    return summary, Evidence(
        label=r.evidence.label, queries=r.evidence.queries, function="agent.reconcile.gap"
    )


def _dashboard_series(inv, ctx, a: NoArgs):
    week = inv.alert.week_start
    found = dashboard_series(ctx, inv.alert.metric, week - timedelta(weeks=7), week)
    if found is None:
        raise ToolError("this metric has no dashboard")
    series, ev = found
    return {"values": {w.isoformat(): v for w, v in series.items()}}, Evidence(
        label=ev.label, queries=ev.queries
    )


def _definition_versions(inv, ctx, a: NoArgs):
    m = _metric(inv, ctx)
    summary = {
        "metric": m.name,
        "current_version": resolve(m, inv.alert.week_start).version,
        "versions": [
            {"version": v.version, "valid_from": v.valid_from.isoformat()} for v in m.versions
        ],
    }
    return summary, Evidence(label=f"{m.name}: definition versions (config)", queries=[])


def _changelog(inv, ctx, a: ChangelogArgs):
    week = inv.alert.week_start
    first, last = week - timedelta(days=a.days), ctx.period.end(week)
    entries = [
        e
        for e in load_changelog(ctx.context_dir)
        if first <= e.date <= last and (a.object is None or e.object == a.object)
    ]
    summary = {
        "entries": [
            {
                "id": e.id,
                "date": e.date.isoformat(),
                "kind": e.kind,
                "object": e.object,
                "summary": e.summary,
                "team": e.team,
            }
            for e in entries
        ]
    }
    return summary, Evidence(label="change log entries (simulated)", queries=[])


def _put_it_back(inv, ctx, a: PairsArgs):
    dimensions = _metric(inv, ctx).dimensions
    for p in a.pairs:  # written into the SQL, so checked like every tool's dimension
        if p.dimension not in dimensions:
            raise ToolError(
                f"unknown dimension {p.dimension}; the dimensions are: {', '.join(dimensions)}"
            )
    result, evidence = restore(
        ctx, inv, [Pair(dimension=p.dimension, segment=p.segment) for p in a.pairs]
    )
    return result.model_dump(), evidence


def _search_docs(inv, ctx, a: SearchArgs):
    if not ctx.index_path.is_file():
        raise ToolError("no document index for this world; search_docs cannot run")
    hits = search(ctx.index_path, a.query, as_of=inv.alert.week_start, period=ctx.period)
    summary = {"hits": [h.model_dump(mode="json") for h in hits]}
    return summary, Evidence(label="document search (corpus; incidents are simulated)", queries=[])


def _run_sql(inv, ctx, a: SqlArgs):
    from agent.guard import guard_sql

    allowed = allowed_tables(ctx.config)
    safe = guard_sql(a.select, allowed)
    rows = run_guarded(ctx.con, safe, allowed)
    summary = {
        "rows": [[_jsonable(v) for v in row] for row in rows[:MAX_SUMMARY_ROWS]],
        "row_count": len(rows),
    }
    return summary, Evidence(label="guarded SELECT", queries=[safe])


TOOLS: dict[str, Tool] = {
    t.name: t
    for t in [
        Tool(
            "segment_history",
            WEEKLY.t("tool_segment_history"),
            SegmentArgs,
            _segment_history,
        ),
        Tool("compare_weeks", WEEKLY.t("tool_compare_weeks"), CompareArgs, _compare_weeks),
        Tool(
            "timing",
            WEEKLY.t("tool_timing"),
            TimingArgs,
            _timing,
        ),
        Tool(
            "mix_within",
            "how each segment of a dimension moved the metric "
            "(for a rate: the mix and within parts)",
            DimensionArgs,
            _mix_within,
        ),
        Tool("data_checks", "the six data checks on one table", TableArgs, _data_checks),
        Tool(
            "reconcile",
            "the dashboard's number against the official definition",
            NoArgs,
            _reconcile,
        ),
        Tool("dashboard_series", WEEKLY.t("tool_dashboard_series"), NoArgs, _dashboard_series),
        Tool(
            "definition_versions",
            "the metric's definition versions and their dates",
            NoArgs,
            _definition_versions,
        ),
        Tool(
            "changelog",
            WEEKLY.t("tool_changelog"),
            ChangelogArgs,
            _changelog,
        ),
        Tool(
            "put_it_back",
            "put the named segments (1 to 3) back at their usual level and say whether the "
            "total comes back: explains, explains_part, does_not_explain or cannot_run",
            PairsArgs,
            _put_it_back,
        ),
        Tool(
            "search_docs",
            WEEKLY.t("tool_search_docs"),
            SearchArgs,
            _search_docs,
        ),
        Tool(
            "run_sql",
            "fallback only: one read-only SELECT on the configured views",
            SqlArgs,
            _run_sql,
        ),
    ]
}


def call_tool(
    inv: Investigation,
    ctx: RunContext,
    name: str,
    raw_args: dict,
    step: int,
    phase: str = "loop",
) -> tuple[Investigation, ToolCall, dict | None]:
    """Run one tool. Returns the updated record, the call's log entry, and the summary
    (None when the request was refused; the log entry then says why)."""
    tool = TOOLS.get(name)
    if tool is None:
        error = f"unknown tool {name}; the tools are: {', '.join(TOOLS)}"
        call = ToolCall(
            step=step, tool=name, args=raw_args, evidence_id=None, error=error, phase=phase
        )
        return _logged(inv, call), call, None
    try:
        args = tool.args_model.model_validate(raw_args)
        dimension = getattr(args, "dimension", None)
        dimensions = _metric(inv, ctx).dimensions
        if dimension is not None and dimension not in dimensions:
            raise ToolError(
                f"unknown dimension {dimension}; the dimensions are: {', '.join(dimensions)}"
            )
        summary, evidence = tool.run(inv, ctx, args)
        rows = capture(ctx.con, evidence.queries)
    except ValidationError as err:
        problems = "; ".join(f"{'.'.join(map(str, e['loc']))}: {e['msg']}" for e in err.errors())
        call = ToolCall(
            step=step,
            tool=name,
            args=raw_args,
            evidence_id=None,
            error=f"bad arguments: {problems}",
        )
        return _logged(inv, call), call, None
    except KeyError as err:  # a lookup the tool did not guard: a refusal, not a crash (D-080)
        error = f"the tool could not read {err.args[0]}"
        call = ToolCall(
            step=step, tool=name, args=raw_args, evidence_id=None, error=error, phase=phase
        )
        return _logged(inv, call), call, None
    except (ToolError, SqlRejected, ValueError, duckdb.Error) as err:
        # a database error (a wrong column, say) is a reason the model can read (review C1)
        error = str(err).splitlines()[0] if str(err) else type(err).__name__
        call = ToolCall(
            step=step, tool=name, args=raw_args, evidence_id=None, error=error, phase=phase
        )
        return _logged(inv, call), call, None

    evidence_id = f"ev-{len(inv.evidence) + 1}"
    evidence = evidence.model_copy(update={"result": summary, "rows": rows})
    call = ToolCall(
        step=step, tool=name, args=raw_args, evidence_id=evidence_id, error=None, phase=phase
    )
    inv = inv.model_copy(update={"evidence": {**inv.evidence, evidence_id: evidence}})
    return _logged(inv, call), call, summary


def _logged(inv: Investigation, call: ToolCall) -> Investigation:
    return inv.model_copy(update={"tool_calls": [*inv.tool_calls, call]})
