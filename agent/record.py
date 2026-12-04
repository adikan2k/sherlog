"""The investigation record: what every stage reads and adds to.

A run starts with an Alert. Each stage fills in one part of the Investigation
and passes it on. The printed report and the saved JSON are both made from this
record alone, so every number in them can be traced to a part of it.
"""

from datetime import date
from typing import Any, Literal

from pydantic import BaseModel, field_validator

CauseType = Literal[
    "pipeline_data_bug",
    "dashboard_logic_bug",
    "definition_change",
    "internal_business_change",
    "external_event",
    "no_real_change",
]


class Evidence(BaseModel):
    """How one reported number was produced, so it can be produced again.

    Either `queries` holds one SQL statement whose result is the number, or it
    holds the input queries and `function` names the pure Python function that
    turned their results into the number.
    """

    label: str
    queries: list[str]  # complete SQL text, dates written in, runnable as is
    function: str | None = None  # dotted name, for example "agent.stats.robust_band"
    result: Any = None
    rows: list | None = None  # raw rows of each query, kept so a re-run can be compared


class Alert(BaseModel):
    """What the on-call analyst was told: this metric, this week."""

    metric: str
    # the Monday the week starts on, or the day itself for daily data (D-080). The record does
    # not know the grain, so it is checked where an alert enters (agent/period.py check_start).
    week_start: date


class BaselineResult(BaseModel):
    """Did the number move, compared with its own recent past?"""

    status: Literal["moved", "no_real_change", "too_little_history"]
    value: float | None  # the metric in the alert week
    baseline: float | None  # median of the 4 weeks before
    change: float | None  # value against baseline
    change_as: Literal["relative", "points"]
    centre: float | None  # the normal band, from past weeks' changes
    spread: float | None
    low: float | None
    high: float | None
    distance: float | None  # how many spreads the change is from the centre
    n_history: int  # how many past weeks the band was learned from
    excluded_weeks: int = 0  # past weeks left out because of a calendar event (D-044)
    band_note: str | None = None  # why the calendar exclusion was not applied, if it wasn't
    evidence: list[Evidence]


class ChangeHit(BaseModel):
    """A change-log entry near the alert date that touches something the metric uses."""

    id: str
    date: date
    kind: str
    object: str
    summary: str
    team: str


class CheckResult(BaseModel):
    """One data-health check on one table."""

    check: Literal[
        "pipeline_log", "completeness", "duplicates", "units", "time_of_day", "precision"
    ]
    passed: bool
    table: str
    pipeline: str | None
    dates: list[date]  # the days that failed, if any
    detail: str
    evidence: Evidence


class RankedItem(BaseModel):
    """One segment the attribution engine thinks explains the move."""

    dimension: str
    segment: str
    explained_share: float  # share of the total change this segment accounts for
    surprise: float  # how much this segment's share of the total moved
    mechanism: Literal["within", "mix"] | None = None


class Attribution(BaseModel):
    ranked: list[RankedItem]
    mechanism: Literal["within", "mix"] | None
    direction_agrees: bool  # segment gap and headline change point the same way
    note: str | None
    evidence: list[Evidence]


class ReconcileResult(BaseModel):
    """The dashboard's number against the official definition (decision D-029)."""

    dashboard: str
    official: dict[str, float | None]  # week ISO -> value, the alert week and the 4 before
    reported: dict[str, float | None]
    gap_alert: float | None
    max_gap_before: float | None
    mismatch: bool
    evidence: Evidence


class SegmentFinding(BaseModel):
    """One segment judged against its own weekly history (decision D-031)."""

    dimension: str
    segment: str
    value: float | None
    baseline: float | None
    change: float | None
    low: float | None
    high: float | None
    distance: float | None
    status: str
    impact: float | None  # how much its move matters to the total (share of the total)
    flagged: bool
    contrib: float | None = None  # how much it moved the total, as a share of its baseline (D-045)
    contrib_distance: float | None = None  # how unusual that is for this segment
    contrib_flagged: bool = False  # the calibrated contribution test fired
    share_move: float | None = None  # its share of the total now, minus its usual (D-057)
    share_distance: float | None = None  # how unusual that share move is for this segment
    share_flagged: bool = False  # the calibrated share-shift test fired
    claim_flagged: bool = False  # a business entry names it and it passed the claim test (D-064)
    claim_source: str | None = None  # the change-log id of that entry
    restored_change: float | None = None  # the total's change with this segment put back (D-071)

    @property
    def any_flag(self) -> bool:
        """Its band, the contribution, share-shift or claim test says it moved."""
        return self.flagged or self.contrib_flagged or self.share_flagged or self.claim_flagged


class ScanResult(BaseModel):
    findings: list[SegmentFinding]
    evidence: list[Evidence]


class Classification(BaseModel):
    cause_type: CauseType | None
    object: str | None  # the table, for a data bug
    rule: str  # which rule decided it
    cause_id: str | None = None  # the agent's cause id from semantic/causes.yaml


class Routing(BaseModel):
    owners: list[str]  # first-named first; empty means nobody needs to act
    reason: str


class Pair(BaseModel):
    """One segment of one dimension, for example customer_state = SP."""

    dimension: str
    segment: str


class Answer(BaseModel):
    """What a row concludes; the scorer reads only this (decision D-032)."""

    cause_type: CauseType | None  # None means the row abstained ("I don't know")
    object: str | None  # a table, dashboard or metric, where the cause type has one
    pairs: list[Pair]  # up to three segments, best first
    cause_id: str | None  # an id from semantic/causes.yaml
    mechanism: Literal["within", "mix"] | None
    owners: list[str]
    confidence: Literal["high", "medium", "low"] | None  # None for rule-based rows
    text: str | None


class ToolCall(BaseModel):
    """One request the agent made to a tool, and what came of it."""

    step: int
    tool: str
    args: dict
    evidence_id: str | None
    error: str | None
    phase: Literal["loop", "verify"] = "loop"  # the model asked, or code's verify step did


Label = Literal["supported", "ruled_out", "unclear"]


class ProposedHypothesis(BaseModel):
    """A cause the model proposes to test (DESIGN-WEEK2 6.3). Every field is required,
    because the API's strict structured outputs allow no defaults."""

    id: str
    cause_type: CauseType
    object: str | None  # a table, dashboard or metric, where the cause type has one
    pairs: list[Pair]  # the segments the claim is about

    cause_id: str  # an id from semantic/causes.yaml, or "unknown"
    claim: str
    test_plan: list[str]  # the tools it means to use
    starts_on: date | None  # the day it claims the change began (the timing rule, D-047)
    source: str | None  # the change-log id the claim rests on, or None (the claim test, D-064)

    @field_validator("pairs")
    @classmethod
    def _at_most_three(cls, value):
        return value[:3]  # the put-it-back test and the answer take 3 at most


class Hypothesis(ProposedHypothesis):
    """A proposed cause with its verdict: the model's label, then the code rules (D-035)."""

    label: Label = "unclear"
    cites: list[str] = []  # evidence ids
    rule_note: str | None = None  # why code overrode the model's label, if it did


class Adjudication(BaseModel):
    """Code's verdict on the agent's evidence (DESIGN-WEEK2 6.5, decision D-036)."""

    rerun: dict[str, bool]  # evidence id -> did the re-run match what was stored
    validity: float  # share of cited evidence that re-ran to the same numbers
    uncovered: list[Pair]  # top flagged segments no hypothesis names
    confidence: Literal["high", "medium", "low"]
    abstain: bool
    reasons: list[str]


class Calibration(BaseModel):
    """The confidence number code computes from its own checks (D-092). `p` is None when
    the dataset has no fitted coefficients; it never changes the answer, and the report
    prints it only when `shown`."""

    features: dict[str, float]  # agent.calibrate.FEATURES -> value
    p: float | None  # the chance the main claim is right
    inconclusive: bool | None  # p below agent.calibrate.INCONCLUSIVE; None when p is None
    shown: bool = False


class Review(BaseModel):
    """What the person approving the report decided (DESIGN-WEEK2 6.7, decision D-037)."""

    action: Literal["approve", "edit", "reject"]
    cause_type: CauseType | None = None  # an edit's corrections
    object: str | None = None
    owners: list[str] = []
    cause_id: str | None = None
    reason: str | None = None


class ColumnChoice(BaseModel):
    """Which columns a run scanned, and who chose them (D-091). `reasons` are the model's
    one-line notes per picked column; they are kept for the record, never put in an answer."""

    how: Literal["hand", "scan", "pick"]
    columns: list[str]
    fallback: bool = False  # the pick left nothing usable, so the whole shortlist was scanned
    reasons: dict[str, str] = {}


class Investigation(BaseModel):
    dataset: str
    alert: Alert
    baseline: BaselineResult | None = None
    changes: list[ChangeHit] = []
    checks: list[CheckResult] = []
    reconcile: ReconcileResult | None = None
    scan: ScanResult | None = None
    attribution: Attribution | None = None
    classification: Classification | None = None
    routing: Routing | None = None
    answer: Answer | None = None
    evidence: dict[str, Evidence] = {}  # what the agent's tools found, by id
    tool_calls: list[ToolCall] = []
    hypotheses: list[Hypothesis] = []
    loop_steps: int = 0  # steps the test loop used (served searches use none, D-058)
    stop_reason: str | None = None  # why the test loop ended
    adjudication: Adjudication | None = None
    review: Review | None = None
    escalated: bool = False  # the cascade row handed this case to the full agent (D-049)
    columns: ColumnChoice | None = None  # D-091: set when a row chose the columns to scan
    rules_answer: Answer | None = None  # D-092: the rules' answer, kept before draft replaces it
    calibration: Calibration | None = None  # D-092: set by the calibrate node
