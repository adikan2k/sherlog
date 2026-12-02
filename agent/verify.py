"""The verify step: code runs each hypothesis's required tests, then decides
(decisions D-041, D-047, D-050).

The model may skip a test or run out of steps (F-008); the verdict does not depend on
it. First code adds a hypothesis for each cause its own stages point to that no
hypothesis covers (`code_hypotheses`), so the model's list can widen the search but never
narrow it. Then, for every hypothesis, the ones the model ruled out included, code runs
the tests its cause type needs, reusing any identical call already on the record, adds
their evidence to the hypothesis's citations, and lets `decide` label it. The calls are
ordinary tool calls (phase "verify"), so the adjudicator re-runs their evidence like any
other.
"""

import json
from dataclasses import dataclass
from datetime import timedelta

from agent.claims import PAIRS_PER_ENTRY, _lead, flag_lead, flag_sources
from agent.config import versions_in
from agent.context import RunContext
from agent.record import CauseType, Hypothesis, Investigation, Pair
from agent.stats import BASELINE_WEEKS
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


TOP_SEGMENTS = 3


def _code_hypothesis(
    n: int, cause: CauseType, obj: str | None, pairs: list[Pair], claim: str
) -> Hypothesis:
    return Hypothesis(
        id=f"c{n}",
        cause_type=cause,
        object=obj,
        pairs=pairs,
        cause_id="unknown",
        claim=claim,
        test_plan=[],
        starts_on=None,
        source=None,
    )


def code_hypotheses(inv: Investigation, ctx: RunContext) -> list[Hypothesis]:
    """A hypothesis for each cause code's own stages point to that no hypothesis covers
    (D-050): a table with a failed check, a dashboard mismatch, a new definition, each of
    the top flagged segments no business hypothesis names, and "no real change"."""
    hs = inv.hypotheses
    types = {h.cause_type for h in hs}
    wanted: list[tuple[CauseType, str | None, list[Pair], str]] = []
    bug_tables = {h.object for h in hs if h.cause_type == "pipeline_data_bug"}
    for c in inv.checks:
        if not c.passed and c.table not in bug_tables:
            bug_tables.add(c.table)
            wanted.append(("pipeline_data_bug", c.table, [], f"a data check on {c.table} failed"))
    if inv.reconcile is not None and inv.reconcile.mismatch and "dashboard_logic_bug" not in types:
        d = inv.reconcile.dashboard
        wanted.append(("dashboard_logic_bug", d, [], f"the dashboard {d} disagrees"))
    m = ctx.config.metrics[inv.alert.metric]
    week = inv.alert.week_start
    new = versions_in(m, week - timedelta(weeks=BASELINE_WEEKS), week + timedelta(days=6))
    if new and "definition_change" not in types:
        wanted.append(("definition_change", m.name, [], f"{m.name} has a new definition"))
    claimed = {(p.dimension, p.segment) for h in hs if h.cause_type in BUSINESS for p in h.pairs}
    flagged = [f for f in (inv.scan.findings if inv.scan else []) if f.any_flag][:TOP_SEGMENTS]
    for f in flagged:
        if (f.dimension, f.segment) not in claimed:
            pair = Pair(dimension=f.dimension, segment=f.segment)
            wanted.append(
                ("internal_business_change", None, [pair], f"{f.dimension} = {f.segment} moved")
            )
    if "no_real_change" not in types:
        wanted.append(("no_real_change", None, [], "nothing changed beyond normal variation"))
    return [_code_hypothesis(n, *w) for n, w in enumerate(wanted, 1)]


def _key(tool: str, args: dict) -> tuple[str, str]:
    return tool, json.dumps(args, sort_keys=True)


def time_the_lead(inv: Investigation, ctx: RunContext) -> Investigation:
    """Code runs the timing test on each segment the lead may flag, outside the verify
    limits (at most PAIRS_PER_ENTRY calls), and the lead cites it (D-071, final review
    I1). A call already on the record is reused."""
    lead = _lead(inv)
    if ctx.config.metrics[inv.alert.metric].lead_k is None or lead is None:
        return inv
    cites = list(lead.cites)
    for p in lead.pairs[:PAIRS_PER_ENTRY]:
        args = {"dimension": p.dimension, "segment": p.segment}
        ev = next(
            (c.evidence_id for c in inv.tool_calls if c.tool == "timing" and c.args == args),
            None,
        )
        if ev is None:
            inv, call, _ = call_tool(inv, ctx, "timing", args, step=0, phase="verify")
            ev = call.evidence_id
        if ev and ev not in cites:
            cites.append(ev)
    hypotheses = [h.model_copy(update={"cites": cites}) if h is lead else h for h in inv.hypotheses]
    return inv.model_copy(update={"hypotheses": hypotheses})


def verify(
    inv: Investigation, ctx: RunContext, limits: VerifyLimits = VerifyLimits()
) -> Investigation:
    inv = flag_sources(inv, ctx)  # the model's written leads lower their segments' bar (D-064)
    done = {_key(c.tool, c.args): c.evidence_id for c in inv.tool_calls if c.evidence_id}
    used = 0
    first_code = len(inv.hypotheses)
    inv = inv.model_copy(update={"hypotheses": inv.hypotheses + code_hypotheses(inv, ctx)})
    given = {h.id: (h.label, h.rule_note) for h in inv.hypotheses}  # the model's own labels
    # code's own hypotheses are tested first, so the limits never starve them
    order = list(range(first_code, len(inv.hypotheses))) + list(range(first_code))
    for index in order:
        h = inv.hypotheses[index]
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
    inv = time_the_lead(inv, ctx)
    flagged = flag_lead(inv, ctx)  # the one written lead's lower bar, once its tests ran (D-071)
    if flagged.scan != inv.scan:
        # decide again from the model's own labels, so D-050's notes survive (review I2)
        def as_given(h: Hypothesis) -> Hypothesis:
            label, note = given[h.id]
            return h.model_copy(update={"label": label, "rule_note": note})

        inv = flagged.model_copy(
            update={"hypotheses": [decide(as_given(h), flagged, ctx) for h in flagged.hypotheses]}
        )
    return inv
