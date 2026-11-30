"""The test loop: the model asks for tools, reads their results, and labels each
hypothesis, until it finishes or a limit is reached (DESIGN-WEEK2 6.4, decision D-035).

The model never runs anything itself. A request that cannot be served (an unknown tool,
arguments that fail validation, an identical repeat, a limit reached) is refused with a
reason the model reads on its next step, and still uses up a step.
"""

import json
import time
from dataclasses import dataclass
from typing import Literal

from pydantic import BaseModel

from agent.context import RunContext
from agent.llm import BudgetExceeded, LLMClient, ModelUnavailable
from agent.record import Investigation, Label, ToolCall
from agent.summary import DATA_RULE, schema_text, summarize, tool_result
from agent.tools import TOOLS, call_tool
from agent.verdicts import apply_rules

OUT_OF_MODEL = ("budget reached", "model unavailable")


@dataclass(frozen=True)
class Limits:
    max_steps: int = 12
    max_tool_calls: int = 15
    max_sql: int = 3
    seconds: float = 120.0


class NextStep(BaseModel):
    """One move. Arguments travel as a JSON string: strict structured outputs allow no
    free-form objects, and each tool checks its own arguments anyway."""

    action: Literal["call_tool", "label", "finish"]
    tool: str | None
    args_json: str  # the tool's arguments as a JSON object, "{}" when it takes none
    hypothesis_id: str | None
    label: Label | None
    cites: list[str]  # evidence ids backing the label


def system_prompt(ctx: RunContext, limits: Limits) -> str:
    tools = "\n".join(
        f"- {t.name}{json.dumps(t.args_model.model_json_schema().get('properties', {}))}: "
        f"{t.description}"
        for t in TOOLS.values()
    )
    return (
        "You are an on-call business analyst testing hypotheses about why a metric moved. "
        "Each step, choose one action: call_tool (name a tool and give its arguments as a "
        "JSON object), label (give a hypothesis id, a label of supported, ruled_out or "
        "unclear, and the evidence ids that back it), or finish.\n"
        f"Tools:\n{tools}\n"
        f"Tables and views run_sql may read:\n{schema_text(ctx)}\n"
        f"Limits: {limits.max_steps} steps, {limits.max_tool_calls} tool calls, "
        f"{limits.max_sql} run_sql calls. A repeated identical call is refused.\n"
        "Use run_sql only when no tool fits. Label every hypothesis before you finish. "
        "Code re-checks each supported label against the evidence it cites. " + DATA_RULE
    )


def _hypotheses_text(inv: Investigation) -> str:
    return "\n".join(
        f"- {h.id} [{h.label}] {h.cause_type}"
        f"{f' on {h.object}' if h.object else ''} "
        f"{', '.join(f'{p.dimension} = {p.segment}' for p in h.pairs) or '(no segment)'}: "
        f"{h.claim} (cites: {', '.join(h.cites) or 'none'})"
        for h in inv.hypotheses
    )


def _prompt(summary: str, inv: Investigation, results: list[str], steps_left: int) -> str:
    return (
        f"{summary}\n\nHypotheses:\n{_hypotheses_text(inv)}\n\n"
        f"Results so far:\n{chr(10).join(results) or '(none yet)'}\n\n"
        f"Steps left: {steps_left}."
    )


def _refuse(inv: Investigation, step: int, tool: str, args: dict, reason: str):
    call = ToolCall(step=step, tool=tool, args=args, evidence_id=None, error=reason)
    return inv.model_copy(update={"tool_calls": [*inv.tool_calls, call]}), call


def _serve(inv, ctx, nxt: NextStep, step: int, seen: set, limits: Limits):
    """Run or refuse one tool request. Returns the record, the result line, and whether
    the loop must stop (the tool-call limit)."""
    name = nxt.tool or ""
    try:
        args = json.loads(nxt.args_json or "{}")
    except ValueError as err:
        args = err
    if not isinstance(args, dict):
        inv, call = _refuse(inv, step, name, {}, f"arguments are not a JSON object: {args}")
        return inv, f"step {step} {name}: refused: {call.error}", False

    if len(inv.tool_calls) >= limits.max_tool_calls:
        inv, call = _refuse(inv, step, name, args, "tool-call limit reached")
        return inv, f"step {step} {name}: refused: {call.error}", True
    key = (name, json.dumps(args, sort_keys=True))
    if key in seen:
        inv, call = _refuse(inv, step, name, args, "repeated call: the result is above")
        return inv, f"step {step} {name}: refused: {call.error}", False
    seen.add(key)
    if name == "run_sql" and sum(c.tool == "run_sql" for c in inv.tool_calls) >= limits.max_sql:
        inv, call = _refuse(inv, step, name, args, f"run_sql limit of {limits.max_sql} reached")
        return inv, f"step {step} {name}: refused: {call.error}", False

    inv, call, summary = call_tool(inv, ctx, name, args, step)
    if call.error:
        return inv, f"step {step} {name}: refused: {call.error}", False
    return (
        inv,
        f"step {step} {name} {json.dumps(args)} -> {call.evidence_id}:\n{tool_result(summary)}",
        False,
    )


def _label(inv: Investigation, nxt: NextStep, step: int) -> tuple[Investigation, str]:
    ids = [h.id for h in inv.hypotheses]
    if nxt.hypothesis_id not in ids or nxt.label is None:
        return inv, f"step {step} label: refused: give one of {', '.join(ids)} and a label"
    unknown = [c for c in nxt.cites if c not in inv.evidence]
    cites = [c for c in nxt.cites if c in inv.evidence]
    hypotheses = [
        h.model_copy(update={"label": nxt.label, "cites": cites, "rule_note": None})
        if h.id == nxt.hypothesis_id
        else h
        for h in inv.hypotheses
    ]
    note = f"step {step} label: {nxt.hypothesis_id} is {nxt.label}"
    if unknown:
        note += f" (ignored unknown evidence ids: {', '.join(unknown)})"
    return inv.model_copy(update={"hypotheses": hypotheses}), note


def test_loop(
    inv: Investigation, ctx: RunContext, llm: LLMClient, limits: Limits = Limits()
) -> Investigation:
    if inv.stop_reason in OUT_OF_MODEL:  # hypothesize already ran out: go straight on
        return inv
    started = time.monotonic()
    system, summary = system_prompt(ctx, limits), summarize(inv, ctx)
    results: list[str] = []
    seen: set = set()
    steps, stop = 0, None
    while stop is None:
        if steps >= limits.max_steps:
            stop = "step limit"
            break
        if time.monotonic() - started > limits.seconds:
            stop = "time limit"
            break
        try:
            nxt = llm.complete(
                NextStep,
                system,
                _prompt(summary, inv, results, limits.max_steps - steps),
                step="test_loop",
            )
        except BudgetExceeded:
            stop = "budget reached"
            break
        except ModelUnavailable:
            stop = "model unavailable"
            break
        steps += 1
        if nxt.action == "finish":
            stop = "finished"
        elif nxt.action == "label":
            inv, line = _label(inv, nxt, steps)
            results.append(line)
        else:
            inv, line, at_limit = _serve(inv, ctx, nxt, steps, seen, limits)
            results.append(line)
            if at_limit:
                stop = "tool-call limit"
    checked = [apply_rules(h, inv, ctx) for h in inv.hypotheses]
    return inv.model_copy(update={"hypotheses": checked, "loop_steps": steps, "stop_reason": stop})


test_loop.__test__ = False  # its name starts with "test"; pytest must not collect it
