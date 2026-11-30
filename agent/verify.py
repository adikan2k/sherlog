"""The verify step: code runs each open hypothesis's required tests, then decides
(decisions D-041, D-047).

The model may skip a test or run out of steps (F-008); the verdict does not depend on
it. For every hypothesis the model did not rule out, code runs the tests its cause type
needs, reusing any identical call already on the record, adds their evidence to the
hypothesis's citations, and lets `decide` label it. The calls are ordinary tool calls
(phase "verify"), so the adjudicator re-runs their evidence like any other.
"""

import json
from dataclasses import dataclass

from agent.context import RunContext
from agent.record import Hypothesis, Investigation
from agent.tools import call_tool
from agent.verdicts import BUSINESS, decide


@dataclass(frozen=True)
class VerifyLimits:
    per_hypothesis: int = 4
    total: int = 20


def required_calls(h: Hypothesis, ctx: RunContext) -> list[tuple[str, dict]]:
    """The tests a hypothesis needs, most important first."""
    pair_args = [{"dimension": p.dimension, "segment": p.segment} for p in h.pairs]
    if h.cause_type in BUSINESS:
        calls = [("put_it_back", {"pairs": pair_args[:3]})] if pair_args else []
        if h.starts_on is not None and pair_args:
            calls.append(("timing", pair_args[0]))
        return calls + [("segment_history", a) for a in pair_args]
    if h.cause_type == "pipeline_data_bug" and h.object in ctx.config.tables:
        return [("data_checks", {"table": h.object})]
    if h.cause_type == "dashboard_logic_bug":
        return [("reconcile", {})]
    if h.cause_type == "definition_change":
        return [("definition_versions", {})]
    return []


def _key(tool: str, args: dict) -> tuple[str, str]:
    return tool, json.dumps(args, sort_keys=True)


def verify(
    inv: Investigation, ctx: RunContext, limits: VerifyLimits = VerifyLimits()
) -> Investigation:
    done = {_key(c.tool, c.args): c.evidence_id for c in inv.tool_calls if c.evidence_id}
    used = 0
    for index, h in enumerate(inv.hypotheses):
        if h.label == "ruled_out":
            continue
        cites, made = list(h.cites), 0
        for tool, args in required_calls(h, ctx):
            key = _key(tool, args)
            if key not in done:
                if made >= limits.per_hypothesis or used >= limits.total:
                    break
                inv, call, _ = call_tool(inv, ctx, tool, args, step=0, phase="verify")
                done[key] = call.evidence_id
                made, used = made + 1, used + 1
            if done[key] and done[key] not in cites:
                cites.append(done[key])
        h = h.model_copy(update={"cites": cites})
        hypotheses = list(inv.hypotheses)
        hypotheses[index] = h
        inv = inv.model_copy(update={"hypotheses": hypotheses})
        hypotheses[index] = decide(h, inv, ctx)
        inv = inv.model_copy(update={"hypotheses": hypotheses})
    return inv
