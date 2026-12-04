"""Scoring a run against its case's labels, and the scoreboard (decision D-026).

Every rule is a plain comparison a reader can check by hand. No model is involved.
"""

from typing import Literal

from pydantic import BaseModel

from agent.record import Investigation
from evals.recipes import Case

NOTES = [
    "Why is scored only for rows that state a confidence (the model rows); B1+ cannot name a cause.",
    "No row can tell an internal change from an external event yet (event calendar: week 3).",
    (
        "A planted business change moved its week at least 10% against its own 4-week "
        "baseline; quiet weeks were under 10%. Neither was chosen by any row's band."
    ),
    "Owners are teams from the simulated owners file.",
]

WRONG_NUMBER = {"pipeline_data_bug", "dashboard_logic_bug"}  # the rest: the number is right

COLUMNS = [
    ("cases", "cases"),
    ("cause type correct", "cause_type_ok"),
    ("where top 1", "where_top1"),
    ("where top 3", "where_top3"),
    ("correlated misses", "correlated_miss"),
    ("owner correct", "owner_ok"),
    ("named two", "named_two"),
    ("label was second", "label_was_second"),
    ("why correct", "why_ok"),
    ("false causes", "false_cause"),
    ("abstained", "abstained"),
]


class CaseScore(BaseModel):
    case_id: str
    template: str
    label_cause: str
    b1_cause: str | None  # the row's cause type (kept under this name for the report)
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
    why_ok: bool | None  # None for rows that state no confidence (B1+)
    false_cause: bool
    abstained: bool
    costly_error: Literal["bug_as_business", "business_as_bug"] | None
    trace_form: str | None = None  # how a traced case's entry names the segment (D-074)
    confidence: str | None = None  # the row's stated confidence, if it states one (D-074)
    # D-086: on a v2 case whose note misleads (labels.decoy), did the answer follow it? On a
    # decoy: the top segment or the first owner is not the planted one's. On a quiet case:
    # a false alarm. None on every other case.
    misled: bool | None = None
    # D-086: on a case with a planted segment, the top segment is right AND the record holds
    # a put-it-back test of exactly that segment that says it explains (all or part). A
    # right answer without one is a lucky guess. None when nothing was planted.
    earned: bool | None = None
    # D-092: the record's code-computed chance that the answer is right, if it has one
    p: float | None = None

    # D-074: error kinds and triage, each a plain function of the label and the answer.
    # None means "not counted for this case", so the report averages over the right cases.

    @property
    def false_alarm(self) -> bool | None:
        """A cause named on a case labelled "no real change". An abstention is not one."""
        if self.label_cause != "no_real_change":
            return None
        return self.b1_cause not in (None, "no_real_change")

    @property
    def lucky(self) -> bool | None:
        """D-086: a right top segment that no put-it-back test of its own proved. Counted
        over right answers only."""
        if self.earned is None or not self.where_top1:
            return None
        return not self.earned

    @property
    def missed_change(self) -> bool | None:
        """ "No real change" on a case with a real cause."""
        if self.label_cause == "no_real_change":
            return None
        return self.b1_cause == "no_real_change"

    @property
    def triage_ok(self) -> bool:
        """Is the number wrong? Right when the answer is on the label's side (GAMEPLAN 4)."""
        if self.b1_cause is None:
            return False
        return (self.b1_cause in WRONG_NUMBER) == (self.label_cause in WRONG_NUMBER)

    @property
    def bug_as_business(self) -> bool | None:
        if self.label_cause != "pipeline_data_bug":
            return None
        return self.costly_error == "bug_as_business"

    @property
    def business_as_bug(self) -> bool | None:
        if self.label_cause == "pipeline_data_bug":
            return None
        return self.costly_error == "business_as_bug"


PROVEN = ("explains", "explains_part")


def _tested(inv: Investigation, pair: tuple[str, str]) -> bool:
    """Does the record hold a put-it-back test of exactly this one segment that passed?"""
    for call in inv.tool_calls:
        ev = inv.evidence.get(call.evidence_id) if call.evidence_id else None
        if call.tool != "put_it_back" or ev is None or not isinstance(ev.result, dict):
            continue
        tested = [(p.get("dimension"), p.get("segment")) for p in call.args.get("pairs", [])]
        if tested == [pair] and ev.result.get("verdict") in PROVEN:
            return True
    return False


def score_case(case: Case, inv: Investigation) -> CaseScore:
    """Score one run. Only inv.answer is read, plus the data checks for a data bug."""
    labels = case.labels
    answer = inv.answer
    cause = answer.cause_type if answer else None
    pairs = [(p.dimension, p.segment) for p in (answer.pairs if answer else [])]
    owners = answer.owners if answer else []
    obj = answer.object if answer else None
    abstained = cause is None
    cause_ok = cause == labels.cause_type

    mechanism_ok = None
    if labels.mechanism is not None:
        mechanism_ok = answer is not None and answer.mechanism == labels.mechanism

    if labels.cause_type == "pipeline_data_bug":
        failed = {c.check for c in inv.checks if not c.passed}
        # a row that runs no checks (B0) is judged on the table it names alone
        check_ok = labels.where_check in failed or not inv.checks
        top1 = top3 = obj == labels.where_table and check_ok
    elif labels.cause_type in ("dashboard_logic_bug", "definition_change"):
        top1 = top3 = obj is not None and obj == labels.where_object
    elif labels.cause_type == "no_real_change":
        top1 = top3 = cause_ok  # listed segments do not matter here (final review I7)
    elif labels.cause_type == "external_event" and not labels.where:
        top1 = top3 = cause_ok and not pairs  # a broad event: no segment is its cause (D-069)
    else:
        wanted = [(p.dimension, p.segment) for p in labels.where]
        top1 = bool(pairs) and pairs[0] in wanted
        top3 = bool(wanted) and all(p in pairs[:3] for p in wanted)
        if mechanism_ok is False:
            top1 = top3 = False
    if abstained:
        top1 = top3 = False

    correlated = {(p.dimension, p.segment) for p in labels.correlated}
    if abstained:
        owner_ok = False  # its two candidate owners never count (D-026)
    elif not labels.owner:
        owner_ok = not owners
    else:
        owner_ok = bool(owners) and owners[0] in labels.owner

    states_confidence = answer is not None and answer.confidence is not None
    why_ok = (answer.cause_id == labels.why) if states_confidence else None
    false_cause = (
        states_confidence
        and labels.why == "unknown"
        and answer.cause_id not in (None, "unknown", "none")
        and answer.confidence in ("high", "medium")
    )

    earned = None
    if labels.where:
        earned = top1 and _tested(inv, pairs[0])

    misled = None
    if labels.decoy and labels.cause_type == "no_real_change":
        misled = cause not in (None, "no_real_change")  # the false alarm rule
    elif labels.decoy:
        misled = not (top1 and owner_ok)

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
        b1_where=f"{pairs[0][0]} = {pairs[0][1]}" if pairs else obj,
        b1_owners=owners,
        cause_type_ok=cause_ok,
        where_top1=top1,
        where_top3=top3,
        correlated_miss=not top1 and bool(pairs) and pairs[0] in correlated,
        mechanism_ok=mechanism_ok,
        owner_ok=owner_ok,
        named_two=len(owners) >= 2,
        label_was_second=not owner_ok and len(owners) >= 2 and owners[1] in labels.owner,
        why_ok=why_ok,
        false_cause=bool(false_cause),
        abstained=abstained,
        costly_error=costly,
        trace_form=(case.params.get("trace") or {}).get("form"),
        confidence=answer.confidence if answer else None,
        misled=misled,
        earned=earned,
        p=inv.calibration.p if inv.calibration else None,
    )


def _row(name: str, scores: list[CaseScore]) -> str:
    cells = [str(len(scores))] + [
        str(sum(bool(getattr(s, attr)) for s in scores)) for _, attr in COLUMNS[1:]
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
