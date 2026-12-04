"""The agent's cause type: the model proposes, code checks it against B1+'s facts
(DESIGN-WEEK2 6.6, decision D-036). Then routing, the Week-1 lookup.

The overrides, each falling back to B1+'s own classification:
- a data bug needs a failed check; and when any check failed, B1+'s data bug stands;
- a dashboard bug needs a reconcile mismatch;
- a definition change needs a new version in the window;
- "no real change" is not allowed while a segment is flagged.
When the adjudicator abstains, there is no cause type and two candidate owners are named.
"""

from datetime import timedelta

from pydantic import BaseModel

from agent.causes_rules import external_or_internal, winning_causes
from agent.config import versions_in
from agent.context import RunContext
from agent.hypothesize import CAUSE_TYPES
from agent.llm import BudgetExceeded, LLMClient, ModelUnavailable
from agent.record import CauseType, Classification, Hypothesis, Investigation, Routing
from agent.route import _lookup, _lookup_segment, load_owners, route_stage
from agent.stats import BASELINE_WEEKS
from agent.summary import DATA_RULE, cause_ids, summarize
from agent.test_loop import _hypotheses_text
from agent.verdicts import ranked_causes

BUSINESS = ("internal_business_change", "external_event")
CANDIDATES = 2


class ClassProposal(BaseModel):
    cause_type: CauseType | None
    object: str | None
    cause_id: str


def system_prompt() -> str:
    ids = "\n".join(f"- {k}: {v}" for k, v in cause_ids().items())
    return (
        "You are an on-call business analyst. From the findings and the tested hypotheses, "
        f"name the cause type (one of {', '.join(CAUSE_TYPES)}), its object (the table, "
        "dashboard or metric, where the type has one; otherwise null) and a cause id "
        f"from this list:\n{ids}\nCode checks your answer against the data. " + DATA_RULE
    )


def _prompt(inv: Investigation, ctx: RunContext) -> str:
    notes = "\n".join(f"- {h.id}: {h.rule_note}" for h in inv.hypotheses if h.rule_note) or "(none)"
    a = inv.adjudication
    verdict = "; ".join(a.reasons) if a else "(not adjudicated)"
    return (
        f"{summarize(inv, ctx)}\n\nHypotheses after testing:\n{_hypotheses_text(inv)}\n"
        f"Code's notes on labels:\n{notes}\nAdjudicator: {verdict}"
    )


def check_proposal(p: ClassProposal, inv: Investigation, ctx: RunContext) -> Classification:
    m = ctx.config.metrics[inv.alert.metric]
    week = inv.alert.week_start
    failed = [c for c in inv.checks if not c.passed]
    flagged = any(f.any_flag for f in (inv.scan.findings if inv.scan else []))  # review I7
    new = versions_in(m, week - timedelta(weeks=BASELINE_WEEKS), ctx.period.end(week))
    valid_id = p.cause_id if p.cause_id in cause_ids() else "unknown"
    b1 = inv.classification or Classification(cause_type=None, object=None, rule="none")

    def keep(obj):
        return Classification(cause_type=p.cause_type, object=obj, rule="model", cause_id=valid_id)

    def override(rule):
        cause_id = "none" if b1.cause_type == "no_real_change" else "unknown"
        return Classification(
            cause_type=b1.cause_type,
            object=b1.object,
            rule=f"model+override:{rule}",
            cause_id=cause_id,
        )

    if p.cause_type == "pipeline_data_bug":
        if not failed:
            return override("data_bug_needs_a_failed_check")
        tables = [c.table for c in failed]
        return keep(p.object if p.object in tables else tables[0])
    if failed:
        return override("a_check_failed")
    if p.cause_type == "dashboard_logic_bug":
        if not (inv.reconcile and inv.reconcile.mismatch):
            return override("dashboard_bug_needs_a_mismatch")
        return keep(inv.reconcile.dashboard)
    if p.cause_type == "definition_change":
        if not new:
            return override("definition_change_needs_a_new_version")
        return keep(m.name)
    if p.cause_type == "no_real_change":
        # closing an alert needs every fact to agree (final review I5)
        if flagged:
            return override("no_change_while_a_segment_is_flagged")
        if b1.rule in ("dashboard_mismatch", "new_definition"):
            return override(f"no_change_against_b1_rule_{b1.rule}")
        if inv.baseline is not None and inv.baseline.status == "moved":
            return override("no_change_while_the_total_moved")
    return keep(None)


def _candidate_owner(
    h: Hypothesis, inv: Investigation, ctx: RunContext, owners: dict
) -> str | None:
    if h.cause_type in BUSINESS:
        if h.pairs:
            return _lookup(owners, "dimensions", h.pairs[0].dimension)[0]
        return _lookup(owners, "metrics", inv.alert.metric)[0]
    if h.cause_type == "no_real_change":
        return None
    obj = h.object
    if h.cause_type == "pipeline_data_bug" and obj not in ctx.config.tables:
        obj = ctx.config.metrics[inv.alert.metric].depends_on[0]
    if h.cause_type == "dashboard_logic_bug" and inv.reconcile:
        obj = inv.reconcile.dashboard
    if h.cause_type == "definition_change":
        obj = inv.alert.metric
    c = Classification(cause_type=h.cause_type, object=obj, rule="candidate")
    owners_found = route_stage(inv.model_copy(update={"classification": c}), ctx).routing.owners
    return owners_found[0] if owners_found else None


def abstain_routing(inv: Investigation, ctx: RunContext) -> Routing:
    """Two candidate owners, each with what to check: from the hypotheses not ruled out,
    then B1+'s owners, then the metric's owner."""
    owners = load_owners(ctx.context_dir)
    named: list[tuple[str, str]] = []
    for h in inv.hypotheses:
        if h.label == "ruled_out":
            continue
        owner = _candidate_owner(h, inv, ctx, owners)
        if owner and owner not in [o for o, _ in named]:
            named.append((owner, f"hypothesis {h.id} ({h.cause_type.replace('_', ' ')})"))
    fallback = [
        *(inv.routing.owners if inv.routing else []),
        _lookup(owners, "metrics", inv.alert.metric)[0],
    ]
    for owner in fallback:
        if owner not in [o for o, _ in named]:
            named.append((owner, "the metric's own movement"))
    named = named[:CANDIDATES]
    reason = "I don't know: confidence is low. Candidates: " + "; ".join(
        f"{o} should check {what}" for o, what in named
    )
    return Routing(owners=[o for o, _ in named], reason=reason)


def route_agent(inv: Investigation, ctx: RunContext) -> Investigation:
    c = inv.classification
    if inv.adjudication and inv.adjudication.abstain:
        return inv.model_copy(update={"routing": abstain_routing(inv, ctx)})
    if c and c.cause_type == "external_event":
        return route_stage(inv, ctx)  # broad: the metric's owner (D-048)
    if c and c.cause_type in BUSINESS:
        # the owner of the lead cause the report names (D-087, F-029): a segment's own team
        # when one is listed (F-028, D-082), else its dimension's owner; else Week 1's rule
        owners = load_owners(ctx.context_dir)
        for h in ranked_causes(inv):
            if h.pairs:
                p = h.pairs[0]
                owner, problem = _lookup_segment(owners, p.dimension, p.segment)
                reason = f"{p.dimension} = {p.segment} explains the move ({h.id})"
                routing = Routing(
                    owners=[owner], reason=reason + (f"; {problem}" if problem else "")
                )
                return inv.model_copy(update={"routing": routing})
        as_business = c.model_copy(update={"cause_type": "internal_business_change"})
        routing = route_stage(inv.model_copy(update={"classification": as_business}), ctx).routing
        return inv.model_copy(update={"routing": routing})
    return route_stage(inv, ctx)


def classify_agent(
    inv: Investigation, ctx: RunContext, llm: LLMClient, overrides: bool = True
) -> Investigation:
    if inv.adjudication and inv.adjudication.abstain:
        c = Classification(cause_type=None, object=None, rule="abstain", cause_id=None)
        return route_agent(inv.model_copy(update={"classification": c}), ctx)
    try:
        p = llm.complete(ClassProposal, system_prompt(), _prompt(inv, ctx), step="classify")
    except (BudgetExceeded, ModelUnavailable) as err:
        # no model: B1+'s own classification stands, and the record says why
        b1 = inv.classification or Classification(cause_type=None, object=None, rule="none")
        c = b1.model_copy(update={"rule": f"b1+:{type(err).__name__}"})
        return route_agent(inv.model_copy(update={"classification": c}), ctx)
    if overrides:
        c = check_proposal(p, inv, ctx)
        if c.cause_type in BUSINESS:  # internal or external is decided by code (D-048)
            pairs = [
                p
                for h in winning_causes([h for h in inv.hypotheses if h.label == "supported"])
                if h.cause_type in BUSINESS
                for p in h.pairs
            ]
            kind = external_or_internal(inv, ctx, pairs)
            if kind != c.cause_type:
                c = c.model_copy(update={"cause_type": kind, "rule": f"{c.rule}+override:calendar"})
    else:
        valid_id = p.cause_id if p.cause_id in cause_ids() else "unknown"
        c = Classification(
            cause_type=p.cause_type, object=p.object, rule="model", cause_id=valid_id
        )
    return route_agent(inv.model_copy(update={"classification": c}), ctx)
