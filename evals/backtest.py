"""How often does the detector cry wolf on clean data? (decision D-023)

For every metric and every week of the untouched data, run the noise band and
the four data checks. A week is flagged when the band says it moved or a check
fails. On clean data every flag is a false alarm, except in weeks of real
events, which are listed separately.
"""

from collections.abc import Sequence
from datetime import date, timedelta

from pydantic import BaseModel

from agent.baseline import judge_week
from agent.changes import CHANGE_WINDOW_DAYS_BEFORE
from agent.claims import claim_stat, lead_stat
from agent.context import RunContext
from agent.links import linked_pairs
from agent.metrics import weekly_segments, weekly_series
from agent.record import Alert, Investigation, Pair
from agent.restore import closes_half
from agent.scan import judge_segments
from agent.share import top_share_distance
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
    max_contrib: float | None = None  # the largest segment contribution distance (D-045)
    max_share: float | None = None  # the largest judged share-move distance (D-057)
    max_claim: float | None = None  # the largest claim_stat of a segment a business entry
    # in the window names (D-064); None when no entry is in the window
    worst_claim: float | None = None  # the largest claim_stat in those entries' dimensions
    segment: str | None = None  # "dimension=segment" on a lead backtest row (D-071)
    lead_stat: float | None = None  # its claim_stat if putting it back closes half the move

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


def backtest(
    ctx: RunContext,
    eval_config: EvalConfig,
    with_checks: bool = True,
    business: Sequence[tuple[date, str, Pair]] = (),
) -> BacktestResult:
    """`business`: each harmless background business entry's date, text and the segment it
    was written about (D-064). A week's claim columns read the entries in its change-log
    window and count both that segment and every segment B1+'s rule links from the text,
    since both get the lower bar at run time (review I2)."""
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
            scan_flagged, distances, judged = [], [], []
            if verdict.status != "too_little_history":
                for d, segments in by_dimension.items():
                    for f in judge_segments(
                        d,
                        segments,
                        week,
                        metric,
                        config.data_start,
                        verdict.baseline,
                        ctx.skip_weeks,
                    ):
                        if f.flagged:
                            scan_flagged.append(f"{f.dimension}={f.segment}")
                        if f.contrib_distance is not None:
                            distances.append(f.contrib_distance)
                        judged.append(f)
            window = (week - timedelta(days=CHANGE_WINDOW_DAYS_BEFORE), week + timedelta(days=6))
            near = [(text, pair) for day, text, pair in business if window[0] <= day <= window[1]]
            max_claim = worst_claim = None
            if near and judged:
                named = {(p.dimension, p.segment) for _, p in near}
                named |= {
                    (p.dimension, p.segment)
                    for text, _ in near
                    for p in linked_pairs(text, judged, config)
                }
                dims = {d for d, _ in named}
                stats = {(f.dimension, f.segment): claim_stat(f) or 0.0 for f in judged}
                max_claim = max((stats.get(k, 0.0) for k in named), default=0.0)
                worst_claim = max((v for (d, _), v in stats.items() if d in dims), default=0.0)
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
                    max_contrib=max(distances) if distances else None,
                    max_share=top_share_distance(judged),
                    max_claim=max_claim,
                    worst_claim=worst_claim,
                )
            )
            week += timedelta(weeks=1)
    return BacktestResult(rows=rows)


def lead_backtest(ctx: RunContext, eval_config: EvalConfig) -> BacktestResult:
    """One row per metric, judgeable week and judged segment (D-071): each segment is
    treated as if a written entry named it, and scores its lead_stat when putting it
    back closes at least half of the total's move, else 0. The rate is per segment-week,
    because the agent follows one lead."""
    config = ctx.config
    rows = []
    for name, metric in config.metrics.items():
        series, _ = weekly_series(ctx.con, metric, config.data_start, config.data_end)
        values = {w: v.value for w, v in series.items()}
        by_dimension = {
            d: weekly_segments(ctx.con, metric, d, config.data_start, config.data_end)[0]
            for d in metric.dimensions
        }
        week = config.data_start
        while week <= config.data_end:
            verdict = judge_week(
                values, week, metric.change_as, config.data_start, skip_weeks=ctx.skip_weeks
            )
            if verdict.status != "too_little_history":
                for d, segments in by_dimension.items():
                    for f in judge_segments(
                        d,
                        segments,
                        week,
                        metric,
                        config.data_start,
                        verdict.baseline,
                        ctx.skip_weeks,
                    ):
                        closes = closes_half(f.restored_change, verdict.change)
                        rows.append(
                            BacktestRow(
                                metric=name,
                                week=week,
                                status=verdict.status,
                                failed_checks=[],
                                period=_period(eval_config, week),
                                excluded_reason=eval_config.excluded(week),
                                segment=f"{f.dimension}={f.segment}",
                                lead_stat=(lead_stat(f) or 0.0) if closes else 0.0,
                            )
                        )
            week += timedelta(weeks=1)
    return BacktestResult(rows=rows)


K_GRID = [2.0 + 0.5 * i for i in range(13)]  # 2.0 to 8.0 (D-045)
K_BUDGET = 0.10  # at most 10% of clean weeks flagged, in every period


def choose_k_contrib(
    result: BacktestResult, grid: list[float] = K_GRID
) -> tuple[dict[str, float | None], str]:
    """contrib_k per metric (D-045)."""
    return choose_k(result, "max_contrib", grid)


def choose_k(
    result: BacktestResult,
    column: str,
    grid: list[float] = K_GRID,
    among_present: bool = False,
) -> tuple[dict[str, float | None], str]:
    """Per metric, the smallest k on the grid at which every period's clean-week flag
    rate (the week's `column` at least k) is within budget (None: no k fits, the test
    is off), and the table behind it. Used for contrib_k (D-045) and share_k (D-057).
    `among_present`: count only the weeks where the column has a value (claim_k, D-064)."""
    groups: dict[str, dict[str, list[BacktestRow]]] = {}
    for r in result.rows:
        if among_present and getattr(r, column) is None:
            continue
        if r.status != "too_little_history" and r.excluded_reason is None:
            groups.setdefault(r.metric, {}).setdefault(r.period, []).append(r)
    lines = [
        "| metric | period | judgeable weeks | " + " | ".join(f"k={k:g}" for k in grid) + " |",
        "|---|---|---|" + "---|" * len(grid),
    ]
    chosen: dict[str, float | None] = {}
    for metric, periods in groups.items():

        def rate(rows, k):
            values = [getattr(r, column) for r in rows]
            return sum(v is not None and v >= k for v in values) / len(rows)

        for period, rows in periods.items():
            cells = " | ".join(f"{rate(rows, k):.1%}" for k in grid)
            lines.append(f"| {metric} | {period} | {len(rows)} | {cells} |")
        chosen[metric] = next(
            (k for k in grid if all(rate(rows, k) <= K_BUDGET for rows in periods.values())),
            None,
        )
    return chosen, chr(10).join(lines) + chr(10)
