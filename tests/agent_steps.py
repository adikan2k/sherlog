"""Shared builders for scripted-model tests: loop steps and hypotheses."""

import json

from agent.record import Hypothesis, Pair, ProposedHypothesis
from agent.test_loop import NextStep

NORTH = Pair(dimension="region", segment="north")


def step(action, tool=None, args=None, ids=(), reason=None, cites=()):
    """One move of the test loop: call_tool, rule_out or finish."""
    return NextStep(
        action=action,
        tool=tool,
        args_json=json.dumps(args or {}),
        hypothesis_ids=list(ids),
        reason=reason,
        cites=list(cites),
    )


def hyp(id_="h1", pairs=(NORTH,), cause="internal_business_change", obj=None, starts_on=None):
    return Hypothesis(
        id=id_,
        cause_type=cause,
        object=obj,
        pairs=list(pairs),
        cause_id="unknown",
        claim=f"claim {id_}",
        test_plan=["segment_history"],
        starts_on=starts_on,
        source=None,
    )


def proposed(pairs, claim, cause="internal_business_change", starts_on=None):
    return ProposedHypothesis(
        id="",
        cause_type=cause,
        object=None,
        pairs=pairs,
        cause_id="unknown",
        claim=claim,
        test_plan=["segment_history"],
        starts_on=starts_on,
        source=None,
    )
