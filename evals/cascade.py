"""The cascade row: check first, then escalate (decisions D-043, D-049).

1. B1+'s stages. Its rules 1-3 (a failed check, a dashboard mismatch, a new definition)
   answer on their own, with no model call.
2. Otherwise one B0 call nominates up to 3 segments. Its cause type is never trusted.
3. Code checks the nominees: something happened, and putting them back explains the move.
   If so, that is the answer (internal or external by the calendar rule), written by
   code. If not, the case escalates to the full agent.
"""

from pathlib import Path

from agent.agent_classify import route_agent
from agent.causes_rules import external_or_internal
from agent.context import RunContext
from agent.draft import build_answer, fallback
from agent.graph import investigate
from agent.llm import BudgetExceeded, LLMClient, ModelUnavailable
from agent.record import Alert, Classification, Hypothesis, Investigation
from agent.runner import run_b1
from agent.summary import cause_ids
from agent.tools import call_tool
from agent.verdicts import decide
from evals.b0 import SYSTEM, B0Reply, b0_summary

B1_RULES = ("check_failed", "dashboard_mismatch", "new_definition")


def _escalate(alert, ctx, llm, tracer, runs_dir, corrections_dir, run_id) -> Investigation:
    inv = investigate(
        alert,
        ctx,
        llm,
        mode="agent",
        tracer=tracer,
        runs_dir=runs_dir,
        corrections_dir=corrections_dir,
        run_id=run_id,
    )
    return inv.model_copy(update={"escalated": True})


def run_cascade(
    alert: Alert,
    ctx: RunContext,
    llm: LLMClient,
    tracer=None,
    runs_dir: Path | None = None,
    corrections_dir: Path | None = None,
    run_id: str | None = None,
) -> Investigation:
    inv = run_b1(alert, ctx)
    if inv.classification and inv.classification.rule in B1_RULES:
        return inv.model_copy(
            update={"answer": inv.answer.model_copy(update={"confidence": "medium"})}
        )
    try:
        reply = llm.complete(B0Reply, SYSTEM, b0_summary(ctx, alert), step="b0")
    except (BudgetExceeded, ModelUnavailable):
        reply = None
    args = {
        "alert": alert,
        "ctx": ctx,
        "llm": llm,
        "tracer": tracer,
        "runs_dir": runs_dir,
        "corrections_dir": corrections_dir,
        "run_id": run_id,
    }
    if reply is None or not reply.pairs:
        return _escalate(**args)

    nominated = reply.pairs[:3]
    pair_args = [{"dimension": p.dimension, "segment": p.segment} for p in nominated]
    inv, call, _ = call_tool(inv, ctx, "put_it_back", {"pairs": pair_args}, step=0, phase="verify")
    claim = Hypothesis(
        id="b0",
        cause_type="internal_business_change",
        object=None,
        pairs=nominated,
        cause_id=reply.cause_id if reply.cause_id in cause_ids() else "unknown",
        claim="the segments B0 nominated",
        test_plan=["put_it_back"],
        starts_on=None,
        source=None,
        cites=[call.evidence_id] if call.evidence_id else [],
    )
    claim = decide(claim, inv, ctx)  # something happened, and putting them back explains it
    if claim.label != "supported":
        return _escalate(**args)

    kind = external_or_internal(inv, ctx, nominated)
    c = Classification(cause_type=kind, object=None, rule="cascade", cause_id=claim.cause_id)
    inv = inv.model_copy(update={"hypotheses": [claim], "classification": c})
    inv = route_agent(inv, ctx)
    answer = build_answer(inv, fallback(inv, ctx)).model_copy(update={"confidence": "medium"})
    return inv.model_copy(update={"answer": answer})
