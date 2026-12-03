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
from agent.config import MetricConfig
from agent.context import RunContext
from agent.links import linked_pairs
from agent.metrics import WeekValue, weekly_segments, weekly_series
from agent.record import Alert, BaselineResult, Investigation, Pair, SegmentFinding
from agent.restore import closes_half
from agent.scan import SCAN_BAND_K, SCAN_MIN_IMPACT, judge_segments, segment_push
from agent.share import top_share_distance
from agent.stats import BAND_K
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
    # how many spreads out the total was, and the furthest segment that matters to it: the
    # rate at any band follows from these (D-080); infinite when the past never varied
    band_distance: float | None = None
    scan_distance: float | None = None
    segment: str | None = None  # "dimension=segment" on a lead backtest row (D-071)
    lead_stat: float | None = None  # its lead_stat if putting it back closes half the move
    # [distance, push] for each segment that matters to the total: how far outside its band
    # and how many of the total's spreads its own move shifts the total (D-083)
    scan_sizes: list[list[float]] = []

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


def _all_series(ctx: RunContext, metric: MetricConfig):
    """The metric's values, and each dimension's segment series, over the whole data. Daily
    data is read one weekday at a time, like a run reads it, and put together (D-080)."""
    first, last = ctx.config.data_start, ctx.config.data_end
    starts = [first] if ctx.period.grain == "week" else [first + timedelta(i) for i in range(7)]
    values: dict[date, float | None] = {}
    by_dimension: dict[str, dict[str, dict[date, WeekValue]]] = {d: {} for d in metric.dimensions}
    for start in starts:
        series, _ = weekly_series(ctx.con, metric, start, last, ctx.period)
        values |= {w: v.value for w, v in series.items()}
        for d, merged in by_dimension.items():
            found, _ = weekly_segments(ctx.con, metric, d, start, last, ctx.period)
            for segment, one in found.items():
                merged.setdefault(segment, {}).update(one)
    return values, by_dimension


def _judge(ctx: RunContext, metric: MetricConfig, values, week: date) -> BaselineResult:
    return judge_week(
        values,
        week,
        metric.change_as,
        ctx.config.data_start,
        k=ctx.config.band_k or BAND_K,
        skip_weeks=ctx.skip_weeks,
        period=ctx.period,
        skip=ctx.skip_weeks,
    )


def _judge_segments(
    ctx: RunContext, metric: MetricConfig, dimension, segments, week, baseline, spread=None
):
    return judge_segments(
        dimension,
        segments,
        week,
        metric,
        ctx.config.data_start,
        baseline,
        ctx.skip_weeks,
        ctx.period,
        ctx.config.scan_band_k or SCAN_BAND_K,
        spread,
        ctx.config.scan_min_push,
    )


def _distance(r: BaselineResult | SegmentFinding) -> float | None:
    """Spreads from the centre; infinite when nothing varied and this moved."""
    return float("inf") if r.distance is None and r.status == "moved" else r.distance


def _push(metric: MetricConfig, f: SegmentFinding, verdict: BaselineResult) -> float:
    """The segment's push on the total in spreads; unknown counts as big enough, as the
    scan's own rule does (D-083)."""
    push = segment_push(metric.change_as, f.impact, verdict.baseline, verdict.spread)
    return float("inf") if push is None else push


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
        values, by_dimension = _all_series(ctx, metric)
        for week in ctx.period.walk(config.data_start, config.data_end):
            verdict = _judge(ctx, metric, values, week)
            failed = []
            if with_checks and verdict.status != "too_little_history":
                inv = Investigation(
                    dataset=config.dataset, alert=Alert(metric=name, week_start=week)
                )
                failed = [c.check for c in validate_stage(inv, ctx).checks if not c.passed]
            scan_flagged, distances, judged = [], [], []
            if verdict.status != "too_little_history":
                for d, segments in by_dimension.items():
                    for f in _judge_segments(
                        ctx, metric, d, segments, week, verdict.baseline, verdict.spread
                    ):
                        if f.flagged:
                            scan_flagged.append(f"{f.dimension}={f.segment}")
                        if f.contrib_distance is not None:
                            distances.append(f.contrib_distance)
                        judged.append(f)
            window = (week - timedelta(days=CHANGE_WINDOW_DAYS_BEFORE), ctx.period.end(week))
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
                    excluded_reason=eval_config.excluded(week, ctx.period),
                    scan_flagged=scan_flagged,
                    max_contrib=max(distances) if distances else None,
                    max_share=top_share_distance(judged),
                    max_claim=max_claim,
                    worst_claim=worst_claim,
                    band_distance=_distance(verdict),
                    scan_distance=max(
                        (
                            _distance(f) or 0.0
                            for f in judged
                            if f.impact is not None and f.impact >= SCAN_MIN_IMPACT
                        ),
                        default=None,
                    ),
                    scan_sizes=[
                        [_distance(f) or 0.0, _push(metric, f, verdict)]
                        for f in judged
                        if f.impact is not None and f.impact >= SCAN_MIN_IMPACT
                    ],
                )
            )
    return BacktestResult(rows=rows)


def lead_backtest(ctx: RunContext, eval_config: EvalConfig) -> BacktestResult:
    """One row per metric, judgeable week and judged segment (D-071): each segment is
    treated as if a written entry named it, and scores its lead_stat when putting it
    back closes at least half of the total's move, else 0. The rate is per segment-week,
    because the agent follows one lead."""
    config = ctx.config
    rows = []
    for name, metric in config.metrics.items():
        values, by_dimension = _all_series(ctx, metric)
        for week in ctx.period.walk(config.data_start, config.data_end):
            verdict = _judge(ctx, metric, values, week)
            if verdict.status != "too_little_history":
                for d, segments in by_dimension.items():
                    for f in _judge_segments(
                        ctx, metric, d, segments, week, verdict.baseline, verdict.spread
                    ):
                        closes = closes_half(f.restored_change, verdict.change)
                        rows.append(
                            BacktestRow(
                                metric=name,
                                week=week,
                                status=verdict.status,
                                failed_checks=[],
                                period=_period(eval_config, week),
                                excluded_reason=eval_config.excluded(week, ctx.period),
                                segment=f"{f.dimension}={f.segment}",
                                lead_stat=(lead_stat(f) or 0.0) if closes else 0.0,
                            )
                        )
    return BacktestResult(rows=rows)


K_GRID = [2.0 + 0.5 * i for i in range(13)]  # 2.0 to 8.0 (D-045)
K_BUDGET = 0.10  # at most 10% of clean weeks flagged, in every period


def choose_k_contrib(
    result: BacktestResult, grid: list[float] = K_GRID, budget: float = K_BUDGET
) -> tuple[dict[str, float | None], str]:
    """contrib_k per metric (D-045)."""
    return choose_k(result, "max_contrib", grid, budget=budget)


def choose_k(
    result: BacktestResult,
    column: str,
    grid: list[float] = K_GRID,
    among_present: bool = False,
    budget: float = K_BUDGET,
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
        "| metric | period | rows judged | " + " | ".join(f"k={k:g}" for k in grid) + " |",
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
            (k for k in grid if all(rate(rows, k) <= budget for rows in periods.values())),
            None,
        )
    return chosen, chr(10).join(lines) + chr(10)


BAND_GRID = [2.5, 3.0, 3.5, 4.0, 5.0]  # both written before any daily run (D-080)
SCAN_GRID = [3.5, 4.0, 5.0, 6.0]
SIZE_GRID = [None, 0.5, 1.0, 1.5, 2.0]  # scan_min_push, off first; written before the run (D-083)
SIZE_NOTE = (
    "With the size rule (D-083): a segment counts only if its own move shifts the total by "
    "at least this many of the total's spreads."
)  # scan_min_push, off first; written before the run (D-083)


def choose_bands(
    result: BacktestResult,
    budget: float,
    band_grid: list[float] = BAND_GRID,
    scan_grid: list[float] = SCAN_GRID,
    size_grid: list[float | None] = SIZE_GRID,
) -> tuple[float | None, float | None, float | None, str]:
    """The smallest (band_k, scan_band_k) at which every metric's and period's share of quiet
    periods flagged, by the total's band or a segment's, is within budget, and the table
    behind it. The band comes first: the smallest that fits with some scan band. Both are
    None when no pair fits: a band chosen without the scan would not keep the budget. A
    failed data check is not counted: no band changes it (the summary lists those). (D-080)
    The third value is scan_min_push (D-083): None when a pair fits without it, else the
    smallest push on the grid that makes one fit; the table then shows those rates too."""
    groups: dict[tuple[str, str], list[BacktestRow]] = {}
    for r in result.rows:
        if r.status != "too_little_history" and r.excluded_reason is None:
            groups.setdefault((r.metric, r.period), []).append(r)

    def out(distance, k):
        # a band's edge itself is inside it, as in judge_week
        return k is not None and distance is not None and distance > k

    def scan_hit(r, scan, size):
        if size is None:
            return out(r.scan_distance, scan)
        return scan is not None and any(d > scan and p >= size for d, p in r.scan_sizes)

    def rate(rows, band, scan=None, size=None):
        hit = [out(r.band_distance, band) or scan_hit(r, scan, size) for r in rows]
        return sum(hit) / len(rows)

    def fits(band, scan, size):
        return bool(groups) and all(
            rate(rows, band, scan, size) <= budget for rows in groups.values()
        )

    found = ((b, s, m) for b in band_grid for m in size_grid for s in scan_grid if fits(b, s, m))
    chosen = next(found, (None, None, None))

    columns = [(b, None) for b in band_grid] + [(b, s) for b in band_grid for s in scan_grid]
    names = [f"band {b:g}" if s is None else f"band {b:g}, scan {s:g}" for b, s in columns]
    lines = [
        "| metric | period | judged | " + " | ".join(names) + " |",
        "|---|---|---|" + "---|" * len(columns),
    ]
    for (metric, period), rows in groups.items():
        cells = " | ".join(f"{rate(rows, b, s):.1%}" for b, s in columns)
        lines.append(f"| {metric} | {period} | {len(rows)} | {cells} |")
    if chosen[2] is not None:
        pairs = [(b, s) for b in band_grid for s in scan_grid]
        lines += [
            "",
            SIZE_NOTE,
            "",
            "| metric | period | push | "
            + " | ".join(f"band {b:g}, scan {s:g}" for b, s in pairs)
            + " |",
            "|---|---|---|" + "---|" * len(pairs),
        ]
        for (metric, period), rows in groups.items():
            for m in size_grid[1:]:
                cells = " | ".join(f"{rate(rows, b, s, m):.1%}" for b, s in pairs)
                lines.append(f"| {metric} | {period} | push {m:g} | {cells} |")
    return *chosen, chr(10).join(lines) + chr(10)


def bands_note(
    band: float | None, scan: float | None, budget: float, size: float | None = None
) -> str:
    """What the band report says under its table."""
    if band is None or scan is None:
        return (
            f"No pair on the lists keeps every metric and period within {budget:.0%}. Set "
            "nothing from this table: a setting left out means the weekly constant, which is "
            "noisier than the budget here."
        )
    push = f", scan_min_push {size:g}" if size is not None else ""
    return (
        f"Smallest pair within {budget:.0%} in every metric and period: band_k {band:g}, "
        f"scan_band_k {scan:g}{push}; write them into semantic/<dataset>/dataset.yaml"
    )
