"""Stage 5: did any segment move against its own history? (decision D-031)

The total can sit inside its normal band while one segment collapses: weekly
business data swings a lot in total, much less segment by segment. So every
segment big enough to matter is judged with the same median-and-band rule as the
total, and flagged when it moved outside its own band and the move matters to the
total. B1+ and the agent both see these findings.
"""

from datetime import date, timedelta

from agent.baseline import judge_week
from agent.claims import flag_linked
from agent.config import MetricConfig
from agent.context import RunContext
from agent.contribution import (
    contribution_distance,
    contribution_history,
    contributions,
    judge_contribution,
)
from agent.metrics import MISSING, WeekValue, weekly_segments
from agent.record import BaselineResult, Evidence, Investigation, ScanResult, SegmentFinding
from agent.restore import closes_half, single_restored_change
from agent.share import flag_share_moves, share_history, share_moves
from agent.stats import BASELINE_WEEKS, HISTORY_MAX

SCAN_MIN_SHARE = 0.05  # only segments with at least 5% of the metric are judged
SCAN_MIN_IMPACT = 0.02  # a flagged move is at least 2% of the total's baseline
SCAN_BAND_K = 4.0  # set once from the clean-data backtest (D-031): 3.0 flagged up to 21%


def _sort_key(f: SegmentFinding):
    """Flagged first (by any calibrated test, D-057); then by impact (how much of the total's move the segment explains),
    then by distance. Impact comes first because a segment that only overlaps the real
    cause can sit further outside its own band without explaining as much (Week 2 ruling).
    """
    distance = float("inf") if f.distance is None else f.distance  # zero spread, moved
    return (not f.any_flag, -(f.impact or 0.0), -distance, f.dimension, f.segment)


def judge_segments(
    dimension: str,
    segments: dict[str, dict[date, WeekValue]],
    week: date,
    metric: MetricConfig,
    data_start: date,
    total_baseline: float | None,
    contrib_skip: frozenset[date] = frozenset(),
) -> list[SegmentFinding]:
    """Judge each segment of one dimension against its own weekly history, by its band
    and by its contribution to the total (D-045; event weeks left out of that history)."""
    baseline_weeks = [week - timedelta(weeks=i) for i in range(1, BASELINE_WEEKS + 1)]

    def weight(series: dict[date, WeekValue]) -> float:
        if metric.kind == "ratio":
            return sum(series[w].den or 0.0 for w in baseline_weeks if w in series)
        return sum(series[w].num for w in baseline_weeks if w in series)

    total_weight = sum(weight(s) for s in segments.values())
    this_contrib = contributions(metric, segments, week, data_start)
    contrib_hist = contribution_history(metric, segments, week, data_start, contrib_skip)
    this_share = share_moves(metric, segments, week, data_start)
    share_hist = share_history(metric, segments, week, data_start, contrib_skip)
    findings = []
    for name, series in sorted(segments.items()):
        share = weight(series) / total_weight if total_weight else 0.0
        if name == MISSING or share < SCAN_MIN_SHARE:
            continue
        values = {w: v.value for w, v in series.items()}
        # segment bands keep their whole history: the calendar raised their clean-week
        # false alarms past the budget (owner, 2026-11-30; D-044)
        r = judge_week(values, week, metric.change_as, data_start, k=SCAN_BAND_K)
        impact = None
        if r.value is not None and r.baseline is not None and total_baseline:
            if metric.kind == "ratio":
                impact = share * abs(r.value - r.baseline) / abs(total_baseline)
            else:
                impact = abs(r.value - r.baseline) / abs(total_baseline)
        contrib, contrib_distance, contrib_flagged = judge_contribution(
            metric, name, this_contrib, contrib_hist
        )
        share_past = [h[name] for h in share_hist.values() if h.get(name) is not None]
        share_move = this_share.get(name)  # flagged later, across dimensions (D-057)
        findings.append(
            SegmentFinding(
                dimension=dimension,
                segment=name,
                value=r.value,
                baseline=r.baseline,
                change=r.change,
                low=r.low,
                high=r.high,
                distance=r.distance,
                status=r.status,
                impact=impact,
                flagged=r.status == "moved" and impact is not None and impact >= SCAN_MIN_IMPACT,
                contrib=contrib,
                contrib_distance=contrib_distance,
                contrib_flagged=contrib_flagged,
                share_move=share_move,
                share_distance=contribution_distance(share_past, share_move),
                restored_change=single_restored_change(
                    metric, segments, name, week, total_baseline
                ),
            )
        )
    return findings


def account_for_move(
    findings: list[SegmentFinding], baseline: BaselineResult | None
) -> list[SegmentFinding]:
    """With the total inside its band, mark whether putting each segment back closes at
    least half of the total's move; a flag that does not is not counted (D-072). Outside
    the band, or with no put-back number, `accounts` stays None and nothing changes."""
    if baseline is None or baseline.status != "no_real_change":
        return findings
    return [
        f.model_copy(
            update={
                "accounts": None
                if f.restored_change is None
                else closes_half(f.restored_change, baseline.change)
            }
        )
        for f in findings
    ]


def scan_stage(inv: Investigation, ctx: RunContext) -> Investigation:
    metric = ctx.config.metrics[inv.alert.metric]
    week = inv.alert.week_start
    first = week - timedelta(weeks=HISTORY_MAX + BASELINE_WEEKS)
    total_baseline = inv.baseline.baseline if inv.baseline else None

    findings, evidence = [], []
    for dimension in metric.dimensions:
        segments, seg_evidence = weekly_segments(ctx.con, metric, dimension, first, week)
        judged = judge_segments(
            dimension,
            segments,
            week,
            metric,
            ctx.config.data_start,
            total_baseline,
            ctx.skip_weeks,
        )
        findings += judged
        evidence.append(
            Evidence(
                label=f"{dimension}: every segment's weekly {metric.name} against its own band",
                queries=seg_evidence.queries,
                function="agent.scan.judge_segments",
                result={f.segment: f.change for f in judged},
            )
        )
    findings = flag_share_moves(findings, metric.share_k)
    inv = inv.model_copy(update={"scan": ScanResult(findings=findings, evidence=evidence)})
    findings = flag_linked(inv, ctx)  # B1+ reads the business entries it can (D-064)
    findings = account_for_move(findings, inv.baseline)  # last: every flag is set (D-072)
    findings.sort(key=_sort_key)
    return inv.model_copy(update={"scan": ScanResult(findings=findings, evidence=evidence)})
