"""Everything a weekly run puts into words, for the byte-identity test (D-080): what the model
is shown, and what the report says. tests/fixtures/weekly_text.txt holds it as it was before
the wording moved into the period's text map (commit cda26af)."""

from datetime import timedelta
from pathlib import Path

from agent.baseline import baseline_stage
from agent.corpus import corpus_docs
from agent.draft import _prompt as draft_prompt
from agent.draft import fallback
from agent.graph import _message
from agent.record import Alert, Investigation, Pair
from agent.restore import restore
from agent.runner import run_b1
from agent.summary import summarize
from agent.test_loop import Limits, system_prompt
from agent.tools import call_tool
from evals.b0 import b0_summary
from tests import toy

GOLDEN = Path(__file__).resolve().parent / "fixtures" / "weekly_text.txt"
BREAK = "\n=====\n"
NORTH = {"dimension": "region", "segment": "north"}
CALLS = [
    ("segment_history", NORTH),
    ("compare_weeks", {**NORTH, "weeks": []}),
    ("timing", NORTH),
    ("mix_within", {"dimension": "region"}),
    ("data_checks", {"table": "sales"}),
    ("reconcile", {}),
    ("dashboard_series", {}),
    ("put_it_back", {"pairs": [{"dimension": "region", "segment": "nowhere"}]}),
]


def labels(inv: Investigation) -> list[str]:
    out = []
    for part in (inv.baseline, inv.reconcile, inv.scan, inv.attribution):
        ev = part.evidence if part is not None else []
        out += [e.label for e in (ev if isinstance(ev, list) else [ev])]
    return out + [c.evidence.label for c in inv.checks]


DROP_NORTH_DAY = (
    "DELETE FROM sales WHERE region = 'north' AND sale_id % 10 < 7 "
    "AND CAST(sold_at AS DATE) = DATE '2024-06-26'"
)


def daily_text(ctx) -> str:
    """The same, at daily grain."""
    return weekly_text(ctx, toy.WED)


def weekly_text(ctx, start=toy.WEEK25) -> str:
    alert = Alert(metric="sales", week_start=start)
    inv = run_b1(alert, ctx)
    out = [summarize(inv, ctx), system_prompt(ctx, Limits()), b0_summary(ctx, alert)]
    out += [
        _message(inv, ctx.period),
        fallback(inv, ctx),
        draft_prompt(inv, ctx),
        "\n".join(labels(inv)),
    ]
    out += [d.body for d in corpus_docs(ctx.config) if d.kind == "definition"]
    for name, args in CALLS:
        if name == "compare_weeks":
            args = {**args, "weeks": [(start - timedelta(weeks=1)).isoformat()]}
        inv2, call, summary = call_tool(inv, ctx, name, args, 1)
        label = inv2.evidence[call.evidence_id].label if call.evidence_id else call.error
        out.append(f"{name}: {label}\n{summary}")
    _, ev = restore(ctx, baseline_stage(inv, ctx), [Pair(dimension="region", segment="north")])
    return BREAK.join([*out, ev.label]) + "\n"
