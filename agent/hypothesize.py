"""The model proposes up to five causes to test (DESIGN-WEEK2 6.3, decision D-035)."""

from pydantic import BaseModel, field_validator

from agent.context import RunContext
from agent.llm import BudgetExceeded, LLMClient, ModelUnavailable
from agent.record import CauseType, Hypothesis, Investigation, ProposedHypothesis
from agent.summary import DATA_RULE, cause_ids, summarize

MAX_HYPOTHESES = 5
CAUSE_TYPES = list(CauseType.__args__)


class HypothesisSet(BaseModel):
    hypotheses: list[ProposedHypothesis]

    @field_validator("hypotheses")
    @classmethod
    def _at_most_five(cls, value):
        if len(value) > MAX_HYPOTHESES:
            raise ValueError(f"at most {MAX_HYPOTHESES} hypotheses, got {len(value)}")
        return value


def system_prompt() -> str:
    ids = "\n".join(f"- {k}: {v}" for k, v in cause_ids().items())
    return (
        "You are an on-call business analyst. A metric moved. Code has already measured "
        "it; you propose what could explain it, so code can test each idea.\n"
        f"Propose at most {MAX_HYPOTHESES} hypotheses, most likely first. For each give: "
        f"a cause type (one of {', '.join(CAUSE_TYPES)}); the object (the table for a "
        "pipeline data bug, the dashboard for a dashboard bug, the metric for a "
        "definition change, otherwise null); the segments it is about as "
        'dimension/segment pairs; a cause id from the list below ("unknown" when no '
        "document explains a business change); a one-line claim; and the tools you "
        "would use to test it.\n"
        "Name every FLAGGED segment in some hypothesis, even one you expect to rule out "
        "(a segment can move only because another one did).\n"
        f"Cause ids:\n{ids}\n"
        "Never write a number you did not read in the summary. " + DATA_RULE
    )


def hypothesize(inv: Investigation, ctx: RunContext, llm: LLMClient) -> Investigation:
    try:
        reply = llm.complete(
            HypothesisSet, system_prompt(), summarize(inv, ctx), step="hypothesize"
        )
    except BudgetExceeded:
        return inv.model_copy(update={"stop_reason": "budget reached"})
    except ModelUnavailable:
        return inv.model_copy(update={"stop_reason": "model unavailable"})
    hypotheses = [
        Hypothesis(**{**p.model_dump(include=set(ProposedHypothesis.model_fields)), "id": f"h{i}"})
        for i, p in enumerate(reply.hypotheses, start=1)
    ]
    return inv.model_copy(update={"hypotheses": hypotheses})
