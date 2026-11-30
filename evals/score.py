"""Scoring a run against its case's labels, and the scoreboard (decision D-026).

Every rule is a plain comparison a reader can check by hand. No model is involved.
"""

from typing import Literal

from pydantic import BaseModel

from agent.record import Investigation
from evals.recipes import Case

NOTES = [
    "Why is not scored for B1, by construction: it has no way to name a cause.",
    "B1 cannot tell an internal change from an external event (no event calendar until week 3).",
    "B1 has no definition-change or dashboard rules until week 2.",
    (
        "A planted business change moved its week at least 10% against its own 4-week "
        "baseline; quiet weeks were under 10%. Neither was chosen by B1's band."
    ),
    "Owners are teams from the simulated owners file.",
]

COLUMNS = [
    ("cases", "cases"),
    ("cause type correct", "cause_type_ok"),
    ("where top 1", "where_top1"),
    ("where top 3", "where_top3"),
    ("correlated misses", "correlated_miss"),
    ("owner correct", "owner_ok"),
    ("named two", "named_two"),
    ("label was second", "label_was_second"),
]


class CaseScore(BaseModel):
    case_id: str
    template: str
    label_cause: str
    b1_cause: str | None
    b1_where: str | None
    b1_owners: list[str]
    cause_type_ok: bool
    where_top1: bool
    where_top3: bool
    correlated_miss: bool
    mechanism_ok: bool | None
    owner_ok: bool
    named_two: bool
    label_was_second: bool
    costly_error: Literal["bug_as_business", "business_as_bug"] | None


def score_case(case: Case, inv: Investigation) -> CaseScore:
    labels = case.labels
    cause = inv.classification.cause_type if inv.classification else None
    ranked = inv.attribution.ranked if inv.attribution else []
    pairs = [(i.dimension, i.segment) for i in ranked]
    owners = inv.routing.owners if inv.routing else []
    cause_ok = cause == labels.cause_type

    mechanism_ok = None
    if labels.mechanism is not None:
        mechanism_ok = bool(inv.attribution) and inv.attribution.mechanism == labels.mechanism

    if labels.cause_type == "pipeline_data_bug":
        failed = {c.check for c in inv.checks if not c.passed}
        obj = inv.classification.object if inv.classification else None
        top1 = top3 = obj == labels.where_table and labels.where_check in failed
    elif labels.cause_type == "no_real_change":
        top1 = top3 = cause_ok and not ranked
    else:
        wanted = [(p.dimension, p.segment) for p in labels.where]
        top1 = bool(pairs) and pairs[0] in wanted
        top3 = bool(wanted) and all(p in pairs[:3] for p in wanted)
        if mechanism_ok is False:
            top1 = top3 = False

    correlated = {(p.dimension, p.segment) for p in labels.correlated}
    owner_ok = (not owners) if not labels.owner else (bool(owners) and owners[0] in labels.owner)

    costly = None
    if labels.cause_type == "pipeline_data_bug" and cause in (
        "internal_business_change",
        "no_real_change",
    ):
        costly = "bug_as_business"
    elif labels.cause_type != "pipeline_data_bug" and cause == "pipeline_data_bug":
        costly = "business_as_bug"

    return CaseScore(
        case_id=case.id,
        template=case.template,
        label_cause=labels.cause_type,
        b1_cause=cause,
        b1_where=f"{pairs[0][0]} = {pairs[0][1]}" if pairs else None,
        b1_owners=owners,
        cause_type_ok=cause_ok,
        where_top1=top1,
        where_top3=top3,
        correlated_miss=not top1 and bool(pairs) and pairs[0] in correlated,
        mechanism_ok=mechanism_ok,
        owner_ok=owner_ok,
        named_two=len(owners) >= 2,
        label_was_second=not owner_ok and len(owners) >= 2 and owners[1] in labels.owner,
        costly_error=costly,
    )


def _row(name: str, scores: list[CaseScore]) -> str:
    cells = [str(len(scores))] + [
        str(sum(getattr(s, attr) for s in scores)) for _, attr in COLUMNS[1:]
    ]
    return f"| {name} | " + " | ".join(cells) + " |"


def scoreboard(scores: list[CaseScore]) -> str:
    """Counts per template and in total, then costly errors, notes and one line per case."""
    lines = [
        "| template | " + " | ".join(label for label, _ in COLUMNS) + " |",
        "|---|" + "---|" * len(COLUMNS),
    ]
    templates = list(dict.fromkeys(s.template for s in scores))
    lines += [_row(t, [s for s in scores if s.template == t]) for t in templates]
    lines.append(_row("**total**", scores))

    bug_as_business = sum(s.costly_error == "bug_as_business" for s in scores)
    business_as_bug = sum(s.costly_error == "business_as_bug" for s in scores)
    costly = (
        "Costly errors: "
        f"data bug reported as a business change or no change: {bug_as_business}; "
        f"business change reported as a data bug: {business_as_bug}."
    )
    lines += [
        "",
        costly,
        "",
        *[f"- {note}" for note in NOTES],
        "",
        "| case | template | label | B1 said | B1's top segment | B1's owner | cause | where | owner |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    mark = {True: "yes", False: "no"}
    for s in scores:
        lines.append(
            f"| {s.case_id} | {s.template} | {s.label_cause} | {s.b1_cause or 'cannot judge'} | "
            f"{s.b1_where or '-'} | {', '.join(s.b1_owners) or 'nobody'} | "
            f"{mark[s.cause_type_ok]} | {mark[s.where_top1]} | {mark[s.owner_ok]} |"
        )
    return "\n".join(lines) + "\n"
