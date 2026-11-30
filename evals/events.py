"""Are the real events visible, and do the quoted figures hold up? (decision D-023)

For each real event in the eval config: what the noise band says about its
alert week, and each figure the gameplan quotes, computed once by our own SQL
and compared with the quoted value. Within 10% counts as reproduced. Nothing
here is tuned to match: a figure that does not reproduce is reported as ours.
"""

from pydantic import BaseModel

from agent.baseline import baseline_stage
from agent.context import RunContext
from agent.record import Investigation
from evals.recipes import EvalConfig

REPRODUCED_WITHIN = 0.10


class FigureResult(BaseModel):
    label: str
    ours: float | None
    quoted: float
    unit: str
    reproduced: bool


class EventResult(BaseModel):
    name: str
    metric: str
    week: str
    status: str
    change: float | None
    low: float | None
    high: float | None
    figures: list[FigureResult]


def check_events(ctx: RunContext, eval_config: EvalConfig) -> list[EventResult]:
    results = []
    for event in eval_config.events:
        inv = baseline_stage(Investigation(dataset=ctx.config.dataset, alert=event.alert), ctx)
        b = inv.baseline
        figures = []
        for figure in event.figures:
            ours = ctx.con.execute(figure.sql).fetchone()[0]
            ours = None if ours is None else float(ours)
            close = ours is not None and abs(ours - figure.quoted) <= REPRODUCED_WITHIN * abs(
                figure.quoted
            )
            figures.append(
                FigureResult(
                    label=figure.label,
                    ours=ours,
                    quoted=figure.quoted,
                    unit=figure.unit,
                    reproduced=close,
                )
            )
        results.append(
            EventResult(
                name=event.name,
                metric=event.alert.metric,
                week=event.alert.week_start.isoformat(),
                status=b.status,
                change=b.change,
                low=b.low,
                high=b.high,
                figures=figures,
            )
        )
    return results


def _fmt(x: float | None, unit: str) -> str:
    if x is None:
        return "n/a"
    if unit == "count":
        return f"{x:,.0f}"
    if unit in ("relative", "share"):
        return f"{x:+.1%}" if unit == "relative" else f"{x:.1%}"
    return f"{x:.2f}"


def events_summary(results: list[EventResult]) -> str:
    lines = [
        "| event | alert | band verdict | figure | ours | quoted | reproduced |",
        "|---|---|---|---|---|---|---|",
    ]
    for r in results:
        verdict = r.status
        if r.change is not None and r.low is not None:
            verdict += f" ({r.change:+.3f} vs {r.low:+.3f}..{r.high:+.3f})"
        for f in r.figures:
            lines.append(
                f"| {r.name} | {r.metric} {r.week} | {verdict} | {f.label} | "
                f"{_fmt(f.ours, f.unit)} | {_fmt(f.quoted, f.unit)} | {'yes' if f.reproduced else 'no'} |"
            )
    return "\n".join(lines) + "\n"
