"""The test loop: the model asks for tools, reads their results, and labels each
hypothesis, until it finishes or a limit is reached (DESIGN-WEEK2 6.4, decision D-035).

The model never runs anything itself. A request that cannot be served (an unknown tool,
arguments that fail validation, an identical repeat, a limit reached) is refused with a
reason the model reads on its next step, and still uses up a step. A served document
search uses no step, up to `max_search` a run (D-058): it reads, it tests nothing.
"""

import json
import time
from dataclasses import dataclass
from typing import Literal

from pydantic import BaseModel

from agent.context import RunContext
from agent.llm import BudgetExceeded, LLMClient, ModelUnavailable
from agent.record import Investigation, ToolCall
from agent.summary import DATA_RULE, schema_text, summarize, tool_result
from agent.tools import TOOLS, call_tool

OUT_OF_MODEL = ("budget reached", "model unavailable")


@dataclass(frozen=True)
class Limits:
    max_steps: int = 12
    max_tool_calls: int = 15
    max_sql: int = 3
    max_search: int = 2  # served searches that use no step (D-058)
    hidden: frozenset[str] = frozenset()  # tools this row may not use (B2: search_docs)
    seconds: float = 120.0


class NextStep(BaseModel):
    """One move. The model cannot label anything supported: code decides that after the
    loop (D-041, D-047). Arguments travel as a JSON string: strict structured outputs allow
    no free-form objects, and each tool checks its own arguments anyway."""

    action: Literal["call_tool", "rule_out", "finish"]
    tool: str | None
    args_json: str  # the tool's arguments as a JSON object, "{}" when it takes none
    hypothesis_ids: list[str]  # for rule_out: one or several hypotheses
    reason: str | None  # for rule_out: why, in one line
    cites: list[str]  # for rule_out: evidence ids that show it


NO_RETRIEVAL = Limits(hidden=frozenset({"search_docs"}))  # the B2 row (Task 13)


def system_prompt(ctx: RunContext, limits: Limits) -> str:
    tools = "\n".join(
        f"- {t.name}{json.dumps(t.args_model.model_json_schema().get('properties', {}))}: "
        f"{t.describe(ctx.period)}"
        for t in TOOLS.values()
        if t.name not in limits.hidden
    )
    searches = (
        ""
        if "search_docs" in limits.hidden
        else f"; search_docs: {limits.max_search} calls, which use no step"
    )
    return (
        "You are an on-call business analyst testing hypotheses about why a metric moved. "
        "Each step, choose one action: call_tool (name a tool and give its arguments as a "
        "JSON object), rule_out (name one or more hypotheses, a one-line reason and the "
        "evidence ids that show it), or finish.\n"
        f"Tools:\n{tools}\n"
        f"Tables and views run_sql may read:\n{schema_text(ctx)}\n"
        f"Limits: {limits.max_steps} steps, {limits.max_tool_calls} tool calls, "
        f"{limits.max_sql} run_sql calls{searches}. A repeated identical call is refused.\n"
        "Use run_sql only when no tool fits. Code tests and decides every hypothesis you "
        "leave open; rule one out only with evidence. " + DATA_RULE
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
        f"Open hypotheses: {sum(h.label == 'unclear' for h in inv.hypotheses)}. "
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
    if name in limits.hidden:
        shown = ", ".join(t for t in TOOLS if t not in limits.hidden)
        inv, call = _refuse(inv, step, name, args, f"unknown tool {name}; the tools are: {shown}")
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
    if name == "search_docs" and _searches(inv) >= limits.max_search:
        reason = f"search_docs limit of {limits.max_search} reached"
        inv, call = _refuse(inv, step, name, args, reason)
        return inv, f"step {step} {name}: refused: {call.error}", False

    inv, call, summary = call_tool(inv, ctx, name, args, step)
    if call.error:
        return inv, f"step {step} {name}: refused: {call.error}", False
    return (
        inv,
        f"step {step} {name} {json.dumps(args)} -> {call.evidence_id}:\n{tool_result(summary)}",
        False,
    )


def _searches(inv: Investigation) -> int:
    """Document searches the loop has served so far."""
    return sum(c.tool == "search_docs" and c.error is None for c in inv.tool_calls)


def _rule_out(inv: Investigation, nxt: NextStep, step: int) -> tuple[Investigation, str]:
    ids = {h.id for h in inv.hypotheses}
    named = [i for i in nxt.hypothesis_ids if i in ids]
    cites = [c for c in nxt.cites if c in inv.evidence]
    if not named or not cites:
        return inv, (
            f"step {step} rule_out: refused: name one of {', '.join(sorted(ids))} and cite at "
            "least one evidence id from the results above"
        )
    hypotheses = [
        h.model_copy(update={"label": "ruled_out", "cites": cites, "rule_note": nxt.reason})
        if h.id in named
        else h
        for h in inv.hypotheses
    ]
    return inv.model_copy(update={"hypotheses": hypotheses}), (
        f"step {step} rule_out: {', '.join(named)} ruled out"
    )


def test_loop(
    inv: Investigation, ctx: RunContext, llm: LLMClient, limits: Limits = Limits()
) -> Investigation:
    if inv.stop_reason in OUT_OF_MODEL:  # hypothesize already ran out: go straight on
        return inv
    started = time.monotonic()
    system, summary = system_prompt(ctx, limits), summarize(inv, ctx)
    results: list[str] = []
    seen: set = set()
    steps, turn, stop = 0, 0, None  # steps count against the limit; turns number the calls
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
        steps, turn = steps + 1, turn + 1
        if nxt.action == "finish":
            stop = "finished"
        elif nxt.action == "rule_out":
            inv, line = _rule_out(inv, nxt, turn)
            results.append(line)
        else:
            searched = _searches(inv)
            inv, line, at_limit = _serve(inv, ctx, nxt, turn, seen, limits)
            results.append(line)
            if _searches(inv) > searched:  # a served search uses no step (D-058)
                steps -= 1
            if at_limit:
                stop = "tool-call limit"
    return inv.model_copy(update={"loop_steps": steps, "stop_reason": stop})


test_loop.__test__ = False  # its name starts with "test"; pytest must not collect it
