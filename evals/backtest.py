"""How often does the detector cry wolf on clean data? (decision D-023)

For every metric and every week of the untouched data, run the noise band and
the four data checks. A week is flagged when the band says it moved or a check
fails. On clean data every flag is a false alarm, except in weeks of real
events, which are listed separately.
"""

from datetime import date, timedelta

from pydantic import BaseModel

from agent.baseline import judge_week
from agent.context import RunContext
from agent.metrics import weekly_segments, weekly_series
from agent.record import Alert, Investigation
from agent.scan import judge_segments
from agent.validate import validate_stage
from evals.recipes import EvalConfig


class BacktestRow(BaseModel):
    metric: str
    week: date
    status: str
    failed_checks: list[str]
    period: str
    excluded_reason: str | None
    scan_flagged: list[str] = []  # "dimension=segment" for each flagged segment (D-031)
    band_excluded: int = 0  # history weeks the calendar left out of the band (D-044)

    @property
    def flagged(self) -> bool:
        """Week 1's B1: the total's band or a failed data check."""
        return self.status == "moved" or bool(self.failed_checks)

    @property
    def flagged_b1plus(self) -> bool:
        """B1+: also any segment flagged by the scan."""
        return self.flagged or bool(self.scan_flagged)


class BacktestResult(BaseModel):
    rows: list[BacktestRow]

    def summary(self) -> str:
        """A Markdown table of false-alarm rates, then the real-event weeks."""
        header = (
            "| metric | period | judgeable weeks | flagged (band, checks) | share | "
            "flagged with scan (B1+) | share |"
        )
        lines = [
            header,
            "|---|---|---|---|---|---|---|",
        ]
        groups: dict[tuple[str, str], list[BacktestRow]] = {}
        for row in self.rows:
            if row.status != "too_little_history" and row.excluded_reason is None:
                groups.setdefault((row.metric, row.period), []).append(row)
        for (metric, period), rows in groups.items():
            flagged = sum(r.flagged for r in rows)
            plus = sum(r.flagged_b1plus for r in rows)
            lines.append(
                f"| {metric} | {period} | {len(rows)} | {flagged} | {flagged / len(rows):.1%} | "
                f"{plus} | {plus / len(rows):.1%} |"
            )

        excluded = [r for r in self.rows if r.excluded_reason and r.status != "too_little_history"]
        if excluded:
            lines += [
                "",
                "Weeks inside real-event windows (not counted above):",
                "",
                "| metric | week | event | verdict | failed checks |",
                "|---|---|---|---|---|",
            ]
            for r in excluded:
                checks = ", ".join(r.failed_checks) or "none"
                lines.append(
                    f"| {r.metric} | {r.week} | {r.excluded_reason} | {r.status} | {checks} |"
                )
        return "\n".join(lines) + "\n"


def _period(eval_config: EvalConfig, week: date) -> str:
    for period in eval_config.periods:
        if period.start <= week <= period.end:
            return period.name
    return "all"


def backtest(ctx: RunContext, eval_config: EvalConfig, with_checks: bool = True) -> BacktestResult:
    config = ctx.config
    rows = []
    for name, metric in config.metrics.items():
        series, _ = weekly_series(ctx.con, metric, config.data_start, config.data_end)
        values = {w: v.value for w, v in series.items()}
        # each dimension's segment series once, judged week by week below
        by_dimension = {
            d: weekly_segments(ctx.con, metric, d, config.data_start, config.data_end)[0]
            for d in metric.dimensions
        }
        week = config.data_start
        while week <= config.data_end:
            verdict = judge_week(
                values, week, metric.change_as, config.data_start, skip_weeks=ctx.skip_weeks
            )
            failed = []
            if with_checks and verdict.status != "too_little_history":
                inv = Investigation(
                    dataset=config.dataset, alert=Alert(metric=name, week_start=week)
                )
                failed = [c.check for c in validate_stage(inv, ctx).checks if not c.passed]
            scan_flagged = []
            if verdict.status != "too_little_history":
                for d, segments in by_dimension.items():
                    for f in judge_segments(
                        d, segments, week, metric, config.data_start, verdict.baseline
                    ):
                        if f.flagged:
                            scan_flagged.append(f"{f.dimension}={f.segment}")
            rows.append(
                BacktestRow(
                    metric=name,
                    week=week,
                    status=verdict.status,
                    band_excluded=verdict.excluded_weeks,
                    failed_checks=sorted(set(failed)),
                    period=_period(eval_config, week),
                    excluded_reason=eval_config.excluded(week),
                    scan_flagged=scan_flagged,
                )
            )
            week += timedelta(weeks=1)
    return BacktestResult(rows=rows)
