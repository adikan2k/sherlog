"""Stage 4: does the dashboard agree with the definition? (decision D-029)

Each metric's dashboard is a saved query (simulated) in the run's dashboards
folder. Reconcile computes the alert week and the four weeks before both ways:
through the official definition and through the dashboard's query. A new gap
in the alert week means the number on the dashboard is wrong because of the
dashboard itself, not the data or the business.
"""

from datetime import date, timedelta
from pathlib import Path

from agent.context import RunContext
from agent.metrics import weekly_series
from agent.period import Period
from agent.record import Evidence, Investigation, ReconcileResult
from agent.stats import BASELINE_WEEKS

GAP_THRESHOLD = 0.01  # a new gap larger than 1% of the official value is a mismatch


def _query(path: Path, first_week: date, last_week: date, period: Period) -> str:
    sql = path.read_text(encoding="utf-8")
    end = last_week + period.length
    return sql.replace("{start}", f"DATE '{first_week.isoformat()}'").replace(
        "{end}", f"DATE '{end.isoformat()}'"
    )


def dashboard_name(ctx: RunContext, metric: str) -> str:
    return f"{metric}_{ctx.period.t('dashboard_suffix')}"


def dashboard_series(
    ctx: RunContext, metric: str, first_week: date, last_week: date
) -> tuple[dict[date, float | None], Evidence] | None:
    """The dashboard's value for every week from first_week to last_week, or None if the
    run has no dashboard for this metric. A week the dashboard returns no row for is None."""
    if ctx.dashboards_dir is None:
        return None
    path = ctx.dashboards_dir / f"{metric}.sql"
    if not path.is_file():
        return None
    sql = _query(path, first_week, last_week, ctx.period)
    found = {week: value for week, value in ctx.con.execute(sql).fetchall()}
    series = {}
    week = first_week
    while week <= last_week:
        series[week] = found.get(week)
        week += ctx.period.step
    evidence = Evidence(
        label=f"{dashboard_name(ctx, metric)} dashboard",
        queries=[sql],
        result={w.isoformat(): v for w, v in series.items()},
    )
    return series, evidence


def gap(official: float | None, reported: float | None) -> float | None:
    """|reported - official| / |official|. None when either is missing."""
    if official is None or reported is None:
        return None
    if official == 0:
        return 0.0 if reported == 0 else float("inf")
    return abs(reported - official) / abs(official)


def reconcile_stage(inv: Investigation, ctx: RunContext) -> Investigation:
    metric = ctx.config.metrics[inv.alert.metric]
    week = inv.alert.week_start
    first = week - timedelta(weeks=BASELINE_WEEKS)
    dashboard = dashboard_series(ctx, metric.name, first, week)
    if dashboard is None:
        return inv.model_copy(update={"reconcile": None})
    reported, dash_evidence = dashboard
    official, official_evidence = weekly_series(ctx.con, metric, first, week, ctx.period)

    gaps = {w: gap(official[w].value, reported[w]) for w in official}
    before = [g for w, g in gaps.items() if w != week and g is not None]
    gap_alert = gaps[week]
    max_before = max(before) if before else 0.0
    mismatch = gap_alert is not None and gap_alert > GAP_THRESHOLD and gap_alert > max_before

    name = dashboard_name(ctx, metric.name)
    result = ReconcileResult(
        dashboard=name,
        official={w.isoformat(): v.value for w, v in official.items()},
        reported={w.isoformat(): v for w, v in reported.items()},
        gap_alert=gap_alert,
        max_gap_before=max_before,
        mismatch=mismatch,
        evidence=Evidence(
            label=f"{name} dashboard against the official definition",
            queries=dash_evidence.queries + official_evidence.queries,
            function="agent.reconcile.gap",
            result={w.isoformat(): g for w, g in gaps.items()},
        ),
    )
    return inv.model_copy(update={"reconcile": result})
