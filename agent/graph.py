"""The agent as a LangGraph graph (decisions D-003, D-037).

The nodes, in order: B1+'s nine stages (the same functions run_b1 runs), then
hypothesize, test_loop, adjudicate, classify_agent, draft, approve and deliver. The
state is the investigation record as JSON. `approve` pauses the graph with
`interrupt`; `investigate` shows the person the draft and resumes the same thread with
their answer. In the ablation mode the adjudicator is skipped, the classify overrides
are off and typed numbers are allowed.
"""

import time
from collections.abc import Callable
from functools import partial
from itertools import pairwise
from pathlib import Path
from typing import Literal, TypedDict

import yaml
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt
from pydantic import ValidationError

from agent.adjudicate import adjudicate
from agent.agent_classify import classify_agent
from agent.calibrate import calibrate, load_calibration
from agent.context import RunContext
from agent.draft import BUSINESS, draft
from agent.hypothesize import CAUSE_TYPES, hypothesize
from agent.llm import LLMClient, Usage
from agent.paths import data_dir, repo_root
from agent.period import WEEKLY, Period
from agent.record import Alert, Investigation, Review
from agent.report import VERDICTS, render_report, save_run
from agent.route import load_owners
from agent.runner import STAGES
from agent.summary import cause_ids
from agent.test_loop import NO_RETRIEVAL, Limits, test_loop
from agent.verify import verify

Mode = Literal["agent", "ablation", "no_retrieval"]  # no_retrieval: the B2 row
STAGE_NODES = [s.__name__.removesuffix("_stage") for s in STAGES]
AGENT_NODES = [
    "hypothesize",
    "test_loop",
    "verify",
    "adjudicate",
    "classify_agent",
    "draft",
    "calibrate",  # D-092: code's confidence number; never changes the answer
]
NODES = [*STAGE_NODES, *AGENT_NODES, "approve", "deliver"]


class State(TypedDict):
    inv: dict  # the Investigation as JSON


def check_review(reply, ctx: RunContext) -> tuple[Review | None, str | None]:
    """The reply as a Review, or the reason it is refused (Review Focus 5)."""
    try:
        review = Review.model_validate(reply)
    except ValidationError as err:
        return None, "; ".join(f"{'.'.join(map(str, e['loc']))}: {e['msg']}" for e in err.errors())
    if review.action in ("edit", "reject") and not review.reason:
        return None, f"an {review.action} needs a reason"
    if review.action == "edit":
        owners_file = load_owners(ctx.context_dir)
        teams = sorted(owners_file.get("teams", []))
        objects = sorted(
            {*ctx.config.tables, *owners_file.get("dashboards", {}), *ctx.config.metrics}
        )
        problems = []
        if review.cause_type not in CAUSE_TYPES:
            problems.append(
                f"unknown cause type {review.cause_type}; choose one of {', '.join(CAUSE_TYPES)}"
            )
        unknown = [o for o in review.owners if o not in teams]
        nobody_ok = review.cause_type == "no_real_change"  # it routes to nobody
        if unknown or (not review.owners and not nobody_ok):
            problems.append(
                f"unknown owner(s) {', '.join(unknown) or '(none given)'}; "
                f"choose from {', '.join(teams)}"
            )
        if review.cause_id not in cause_ids():
            problems.append(
                f"unknown cause id {review.cause_id}; choose one of {', '.join(cause_ids())}"
            )
        if review.object is not None and review.object not in objects:
            problems.append(
                f"unknown object {review.object}; choose one of {', '.join(objects)} or none"
            )
        if problems:
            return None, "; ".join(problems)
    return review, None


def _run_stage(stage, ctx: RunContext, inv: Investigation) -> Investigation:
    return stage(inv, ctx)


def _message(inv: Investigation, period: Period = WEEKLY) -> str:
    return (
        "SIMULATED Slack message (mock outbox, not a real channel)\n\n"
        f"{inv.answer.text}\n\n{render_report(inv, period)}\n"
    )


def build_graph(
    ctx: RunContext,
    llm: LLMClient,
    mode: Mode = "agent",
    tracer=None,
    runs_dir: Path | None = None,
    corrections_dir: Path | None = None,
    run_id: str = "run",
):
    runs_dir = runs_dir or data_dir() / "runs"
    corrections_dir = corrections_dir or repo_root() / "evals" / "cases" / "from_review"
    ablation = mode == "ablation"

    def approve(inv: Investigation) -> Investigation:
        payload = {
            "report": inv.answer.text,
            "answer": inv.answer.model_dump(mode="json"),
            "error": None,
        }
        while True:
            review, error = check_review(interrupt(payload), ctx)
            if review is not None:
                return inv.model_copy(update={"review": review})
            payload = {**payload, "error": error}

    def deliver(inv: Investigation) -> Investigation:
        review = inv.review
        if review.action in ("edit", "reject"):
            case = {
                "status": "needs_label_confirmation",
                "run": run_id,
                "dataset": inv.dataset,
                "alert": inv.alert.model_dump(mode="json"),
                "action": review.action,
                "original": inv.answer.model_dump(mode="json"),
                "correction": review.model_dump(mode="json", exclude={"action", "reason"})
                if review.action == "edit"
                else None,
                "reason": review.reason,
            }
            corrections_dir.mkdir(parents=True, exist_ok=True)
            (corrections_dir / f"{run_id}.yaml").write_text(
                yaml.safe_dump(case, sort_keys=False), encoding="utf-8"
            )
        if review.action == "edit":
            corrected = inv.answer.model_copy(
                update={
                    "cause_type": review.cause_type,
                    "object": review.object,
                    "owners": review.owners,
                    "cause_id": review.cause_id,
                    "pairs": inv.answer.pairs if review.cause_type in BUSINESS else [],
                    # F-035: the corrected verdict first; ours is kept, labelled as the original
                    "text": (
                        f"Corrected by the reviewer ({review.reason}): "
                        f"{VERDICTS[review.cause_type]}. "
                        f"Sherlog's original answer, kept for the record: {inv.answer.text}"
                    ),
                }
            )
            inv = inv.model_copy(update={"answer": corrected})
        if review.action != "reject":
            for owner in inv.answer.owners:
                box = runs_dir / inv.dataset / "outbox" / owner
                box.mkdir(parents=True, exist_ok=True)
                (box / f"{run_id}.md").write_text(_message(inv, ctx.period), encoding="utf-8")
        save_run(inv, runs_dir / inv.dataset / f"{run_id}.json")
        return inv

    steps: dict[str, Callable[[Investigation], Investigation]] = {
        name: partial(_run_stage, stage, ctx)
        for name, stage in zip(STAGE_NODES, STAGES, strict=True)
    }
    # D-092: keep the rules' answer before the agent's draft replaces it
    steps["hypothesize"] = lambda inv: hypothesize(
        inv.model_copy(update={"rules_answer": inv.answer}), ctx, llm
    )
    limits = NO_RETRIEVAL if mode == "no_retrieval" else Limits()
    steps["test_loop"] = lambda inv: test_loop(inv, ctx, llm, limits)
    steps["verify"] = lambda inv: verify(inv, ctx)  # code decides, in both modes (D-047)
    if not ablation:
        steps["adjudicate"] = lambda inv: adjudicate(inv, ctx)
    steps["classify_agent"] = lambda inv: classify_agent(inv, ctx, llm, overrides=not ablation)
    steps["draft"] = lambda inv: draft(inv, ctx, llm, typed_numbers_ok=ablation)
    steps["calibrate"] = lambda inv: calibrate(inv, ctx, load_calibration(ctx.config.dataset))
    steps["approve"] = approve
    steps["deliver"] = deliver

    def traced(name: str, fn):
        def node(state: State) -> State:
            started, before = time.perf_counter(), len(llm.usage)
            inv = fn(Investigation.model_validate(state["inv"]))
            if tracer is not None:
                new = llm.usage[before:]
                usage = (
                    Usage(
                        input_tokens=sum(u.input_tokens for u in new),
                        cached_tokens=sum(u.cached_tokens for u in new),
                        output_tokens=sum(u.output_tokens for u in new),
                        usd=sum(u.usd for u in new),
                        cached=any(u.cached for u in new),  # one replayed reply: not live (D-090)
                    )
                    if new
                    else None
                )
                summary = {
                    "hypotheses": len(inv.hypotheses),
                    "tool_calls": len(inv.tool_calls),
                    "stop_reason": inv.stop_reason,
                }
                tracer.record(name, (time.perf_counter() - started) * 1000, usage, summary)
            return {"inv": inv.model_dump(mode="json")}

        return node

    builder = StateGraph(State)
    names = list(steps)
    for name in names:
        builder.add_node(name, traced(name, steps[name]))
    builder.add_edge(START, names[0])
    for a, b in pairwise(names):
        builder.add_edge(a, b)
    builder.add_edge(names[-1], END)
    return builder.compile(checkpointer=InMemorySaver())


def investigate(
    alert: Alert,
    ctx: RunContext,
    llm: LLMClient,
    mode: Mode = "agent",
    approve: Callable[[dict], dict] | None = None,
    tracer=None,
    runs_dir: Path | None = None,
    corrections_dir: Path | None = None,
    run_id: str | None = None,
    escalate_llm: LLMClient | None = None,
) -> Investigation:
    """Run the graph to the approval pause, ask `approve` (None approves), and resume
    the same thread until it finishes. With `escalate_llm`, a run that stopped at the step
    limit is dropped at the pause, before anyone sees it, and redone from the start on
    that client, which does not escalate again (D-053)."""
    run_id = run_id or f"{alert.metric}_{alert.week_start}_{mode}"
    start = Investigation(dataset=ctx.config.dataset, alert=alert)
    for client, last in ((llm, escalate_llm is None), (escalate_llm, True)):
        graph = build_graph(ctx, client, mode, tracer, runs_dir, corrections_dir, run_id)
        config = {"configurable": {"thread_id": run_id}}
        result = graph.invoke({"inv": start.model_dump(mode="json")}, config)
        if last or Investigation.model_validate(result["inv"]).stop_reason != "step limit":
            break
        start = start.model_copy(update={"escalated": True})  # the record says so (D-053)
    while result.get("__interrupt__"):
        payload = result["__interrupt__"][0].value
        reply = approve(payload) if approve is not None else {"action": "approve"}
        result = graph.invoke(Command(resume=reply), config)
    return Investigation.model_validate(result["inv"])
