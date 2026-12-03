"""The draft: the model writes the sentences, code writes every number
(DESIGN-WEEK2 6.6, decision D-036).

The model writes placeholders such as {ev:ev-1.change} or {ev:baseline.change}; `fill`
puts in the stored value, formatted the way the report formats it. A draft with a digit
outside a placeholder is rejected once with the reason; a second bad draft is replaced by
a sentence code writes. The agent's structured Answer is built here too.
"""

import json
import re

from pydantic import BaseModel

from agent.context import RunContext
from agent.llm import BudgetExceeded, LLMClient, ModelUnavailable
from agent.record import Answer, Investigation, Pair
from agent.report import verdict_line
from agent.summary import DATA_RULE, data, rounded, summarize
from agent.test_loop import _hypotheses_text
from agent.verdicts import restore_result, restore_verdict

PLACEHOLDER = re.compile(r"\{ev:([A-Za-z0-9_\-]+)\.([^{}\s]+)\}")
SIGNED = {"change", "gap_alert", "max_gap_before", "low", "high"}  # changes: +12.3%
SHARES = {"impact", "explained_share", "share", "mix", "within", "surprise"}  # 12.3%
BUSINESS = ("internal_business_change", "external_event")
MAX_PAIRS = 3


class Draft(BaseModel):
    text: str


def values(inv: Investigation) -> dict:
    """What a placeholder may name: the baseline, the alert, and each evidence's result;
    once adjudicated, only evidence whose re-run matched (final review I2)."""
    verified = inv.adjudication.rerun if inv.adjudication is not None else None
    out = {
        ev_id: ev.result
        for ev_id, ev in inv.evidence.items()
        if verified is None or verified.get(ev_id) is True
    }
    if inv.baseline is not None:
        out["baseline"] = inv.baseline.model_dump(mode="json", exclude={"evidence"})
    out["alert"] = inv.alert.model_dump(mode="json")
    return out


def _format(key: str, x, change_as: str) -> str:
    if x is None:
        return "n/a"
    if isinstance(x, bool) or not isinstance(x, int | float):
        raise TypeError(f"{key} is not a number")  # text could carry a number of its own
    if key in SIGNED:
        return f"{x * 100:+.1f} points" if change_as == "points" else f"{x:+.1%}"
    if key in SHARES:
        return f"{x:.1%}"
    if isinstance(x, int) or x == int(x):
        return f"{x:,.0f}"
    return f"{x:,.0f}" if abs(x) >= 100 else f"{x:,.2f}"


def _lookup(vals: dict, ev_id: str, path: str):
    node = vals[ev_id]
    for part in path.split("."):
        node = node[int(part)] if isinstance(node, list) else node[part]
    return node


def fill(text: str, inv: Investigation, change_as: str) -> str:
    """Every placeholder replaced by its stored value. KeyError names an unknown one."""
    vals = values(inv)

    def one(match: re.Match) -> str:
        ev_id, path = match.group(1), match.group(2)
        try:
            if ev_id == "alert":  # the alert's own fields: the metric and the week, set by code
                return str(_lookup(vals, ev_id, path))
            return _format(path.split(".")[-1], _lookup(vals, ev_id, path), change_as)
        except (KeyError, IndexError, ValueError, TypeError) as err:
            raise KeyError(f"unknown placeholder {match.group(0)}") from err

    return PLACEHOLDER.sub(one, text)


def typed_digits(text: str) -> list[str]:
    """Digits the model typed itself, outside any placeholder."""
    return re.findall(r"\d+", PLACEHOLDER.sub("", text))


def system_prompt() -> str:
    return (
        "You write the short report an on-call analyst sends to the owning team: two to "
        "four plain sentences on what moved, the cause, and what the team should check. "
        "Never type a number, date or digit. Write each one as a placeholder "
        "{ev:<id>.<path>} naming a value listed under 'Values', for example "
        "{ev:baseline.change} or {ev:ev-1.change}. Code fills them in. " + DATA_RULE
    )


def _prompt(inv: Investigation, ctx: RunContext) -> str:
    c, r, a = inv.classification, inv.routing, inv.adjudication
    return (
        f"{summarize(inv, ctx)}\n\nHypotheses:\n{_hypotheses_text(inv)}\n"
        f"Cause type: {c.cause_type if c else None}; object: {c.object if c else None}.\n"
        f"Owners: {', '.join(r.owners) if r else 'none'} ({r.reason if r else ''}).\n"
        f"Confidence: {a.confidence if a else 'not adjudicated'}.\n"
        f"Values:\n{data(json.dumps(rounded(values(inv)), default=str))}"  # D-052
    )


def fallback(inv: Investigation, ctx: RunContext) -> str:
    """The sentence code writes when the model's drafts are refused."""
    m = ctx.config.metrics[inv.alert.metric]
    b = inv.baseline
    moved = fill("{ev:baseline.change}", inv, m.change_as) if b and b.change is not None else "n/a"
    r = inv.routing
    verdict = verdict_line(inv)
    who = ", ".join(r.owners) if r and r.owners else "nobody"
    stopped = (
        f" The investigation stopped early: {inv.stop_reason}."
        if inv.stop_reason
        in ("budget reached", "model unavailable", "step limit", "time limit", "tool-call limit")
        else ""
    )
    return (
        f"Sherlog: {m.name} {ctx.period.t('answer_when', start=inv.alert.week_start)} changed "
        f"{moved} against {ctx.period.t('answer_baseline')}. Verdict: {verdict}.{stopped} Routed to: {who}."
    )


def _pairs(inv: Investigation) -> list[Pair]:
    cause = inv.classification.cause_type if inv.classification else None
    if cause != "internal_business_change":  # an external event is broad: no segment (D-048)
        return []
    ranked = [h for h in inv.hypotheses if h.label == "supported" and h.cause_type in BUSINESS]
    full = [h for h in ranked if restore_verdict(h, inv) == "explains"]
    if full:
        # a full explanation makes the partial ones redundant (they are echoes), and among
        # full ones the simplest wins: the one covering the least of the total, since
        # naming a whole dimension "explains" everything trivially (D-047)
        def coverage(h):
            share = (restore_result(h, inv) or {}).get("share")
            return share if share is not None else 1.0

        smallest = min(coverage(h) for h in full)
        ranked = [h for h in full if coverage(h) == smallest]
    if not ranked:
        ranked = [h for h in inv.hypotheses if h.label != "ruled_out" and h.cause_type == cause]
    out: list[Pair] = []
    for h in ranked:
        for p in h.pairs:
            if p not in out:
                out.append(p)
    return out[:MAX_PAIRS]


def build_answer(inv: Investigation, text: str) -> Answer:
    c = inv.classification
    cause = c.cause_type if c else None
    return Answer(
        cause_type=cause,
        object=c.object if c else None,
        pairs=_pairs(inv),
        cause_id=c.cause_id if c else None,
        mechanism=inv.attribution.mechanism if inv.attribution and cause in BUSINESS else None,
        owners=inv.routing.owners if inv.routing else [],
        confidence=inv.adjudication.confidence if inv.adjudication else None,
        text=text,
    )


def draft(
    inv: Investigation, ctx: RunContext, llm: LLMClient, typed_numbers_ok: bool = False
) -> Investigation:
    change_as = ctx.config.metrics[inv.alert.metric].change_as
    system, user = system_prompt(), _prompt(inv, ctx)
    text = None
    for _attempt in range(2):
        try:
            reply = llm.complete(Draft, system, user, step="draft")
        except (BudgetExceeded, ModelUnavailable):
            break  # code writes the sentence instead

        typed = typed_digits(reply.text)
        problem = None
        if typed and not typed_numbers_ok:
            problem = f"it contains digits outside placeholders ({', '.join(typed[:5])})"
        else:
            try:
                text = fill(reply.text, inv, change_as)
            except KeyError as err:
                problem = str(err)
        if problem is None:
            break
        user = (
            f"{_prompt(inv, ctx)}\n\nYour last draft was rejected: {problem}. Every digit "
            "must come from a placeholder naming a listed value."
        )
    if text is None:
        text = fallback(inv, ctx)
    return inv.model_copy(update={"answer": build_answer(inv, text)})
