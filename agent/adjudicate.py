"""The adjudicator: code checks the agent's work before anything is drafted
(DESIGN-WEEK2 6.5, decision D-036).

1. Re-run: every evidence a supported hypothesis cites is produced again (the tool
   with the same arguments, or its queries) and compared with what was stored. One
   mismatch and no hypothesis stays supported.
2. Coverage: each of the top three flagged segments must be named by some hypothesis,
   even one that was ruled out. An unnamed one lowers confidence one level.
3. Confidence is computed, never asked: low, unless exactly one hypothesis survives
   with every re-run matching (medium); high when it is also strong (far outside its
   band, explaining half the change, or a data, dashboard or definition rule).
4. Low confidence means the report abstains.
"""

import json
import math

from pydantic_core import to_jsonable_python

from agent.causes_rules import winning_causes
from agent.context import RunContext
from agent.record import Adjudication, Hypothesis, Investigation, Pair
from agent.tools import TOOLS, capture

REL_TOL = 1e-9
TOP_FLAGGED = 3
STRONG_DISTANCE = 4.0
STRONG_SHARE = 0.5
LEVELS = ["low", "medium", "high"]
RULE_CAUSES = ("pipeline_data_bug", "dashboard_logic_bug", "definition_change")


def _json(x):
    """As it would be after a save and a load: pydantic's conversion, then JSON."""
    return json.loads(json.dumps(to_jsonable_python(x)))


def same(a, b) -> bool:
    """Equal, with ints exact and floats to a relative 1e-9, through dicts and lists."""
    if isinstance(a, bool) or isinstance(b, bool):
        return a == b
    if isinstance(a, int) and isinstance(b, int):
        return a == b
    if isinstance(a, int | float) and isinstance(b, int | float):
        return math.isclose(a, b, rel_tol=REL_TOL, abs_tol=0.0) or a == b
    if isinstance(a, dict) and isinstance(b, dict):
        return a.keys() == b.keys() and all(same(a[k], b[k]) for k in a)
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(same(x, y) for x, y in zip(a, b, strict=True))
    return a == b


def rerun(inv: Investigation, ctx: RunContext, evidence_id: str) -> bool:
    ev = inv.evidence.get(evidence_id)
    if ev is None:
        return False
    call = next((c for c in inv.tool_calls if c.evidence_id == evidence_id), None)
    if call is not None:
        tool = TOOLS[call.tool]
        summary, fresh = tool.run(inv, ctx, tool.args_model.model_validate(call.args))
        if not same(_json(summary), _json(ev.result)):
            return False
        return ev.rows is None or same(capture(ctx.con, fresh.queries), _json(ev.rows))
    return ev.rows is not None and same(capture(ctx.con, ev.queries), _json(ev.rows))


def _strong(h: Hypothesis, inv: Investigation) -> bool:
    if h.cause_type in RULE_CAUSES:
        return True
    pairs = {(p.dimension, p.segment) for p in h.pairs}
    far = any(
        (f.dimension, f.segment) in pairs
        and f.distance is not None
        and abs(f.distance) >= STRONG_DISTANCE
        for f in (inv.scan.findings if inv.scan else [])
    )
    big = any(
        (r.dimension, r.segment) in pairs and r.explained_share >= STRONG_SHARE
        for r in (inv.attribution.ranked if inv.attribution else [])
    )
    return far or big


def adjudicate(inv: Investigation, ctx: RunContext) -> Investigation:
    reasons: list[str] = []
    cited = sorted({c for h in inv.hypotheses if h.label == "supported" for c in h.cites})
    results = {ev_id: rerun(inv, ctx, ev_id) for ev_id in cited}
    validity = sum(results.values()) / len(results) if results else 1.0
    hypotheses = inv.hypotheses
    if validity < 1.0:
        failed = ", ".join(k for k, ok in results.items() if not ok)
        reasons.append(f"evidence {failed} did not re-run to the stored numbers")
        hypotheses = [
            h.model_copy(
                update={
                    "label": "unclear",
                    "rule_note": f"cited evidence failed its re-run ({failed})",
                }
            )
            if h.label == "supported"
            else h
            for h in hypotheses
        ]

    named = {(p.dimension, p.segment) for h in hypotheses for p in h.pairs}
    top = [f for f in (inv.scan.findings if inv.scan else []) if f.flagged][:TOP_FLAGGED]
    uncovered = [
        Pair(dimension=f.dimension, segment=f.segment)
        for f in top
        if (f.dimension, f.segment) not in named
    ]

    supported = [h for h in hypotheses if h.label == "supported"]
    # one cause may need several segments (two planted drops, or echoes): count causes,
    # by type and object, not hypotheses (final review I10)
    # precedence first (D-048): a data bug beats the segment that only echoes it
    # one data bug can fail the checks on several tables (a missing day): one cause (F-010)
    causes = {
        (h.cause_type, None if h.cause_type == "pipeline_data_bug" else h.object)
        for h in winning_causes(supported)
    }
    level = 0
    ids = ", ".join(h.id for h in supported)
    if len(causes) == 1 and validity == 1.0:
        level = 2 if any(_strong(h, inv) for h in winning_causes(supported)) else 1
        reasons.append(f"one cause survived ({ids})")
    else:
        reasons.append(f"{len(causes)} causes survived; exactly one is needed")
    if uncovered:
        level = max(0, level - 1)
        names = ", ".join(f"{p.dimension} = {p.segment}" for p in uncovered)
        reasons.append(f"flagged segments no hypothesis names: {names}")

    adjudication = Adjudication(
        rerun=results,
        validity=validity,
        uncovered=uncovered,
        confidence=LEVELS[level],
        abstain=level == 0,
        reasons=reasons,
    )
    return inv.model_copy(update={"hypotheses": hypotheses, "adjudication": adjudication})
