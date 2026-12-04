"""What a planted case is, and the evaluation config of a dataset (decisions D-012, D-022).

A case file says how to rebuild the case (template, seed, parameters) and what
the right answer is (labels). Only the evaluation side reads labels; the agent
is never given a case file.
"""

from datetime import date
from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel

from agent.period import WEEKLY
from agent.period import Period as AlertPeriod
from agent.record import Alert, CauseType, Pair

WherePair = Pair  # one segment of one dimension; the same type the answers use


class Labels(BaseModel):
    """The right answer for a case, scored by evals/score.py (DESIGN 5.1)."""

    cause_type: CauseType
    owner: list[str]  # the team or teams that should act; [] means nobody
    where: list[WherePair] = []  # the planted segment(s), for a business cause
    # segments that moved only because they overlap the planted one
    correlated: list[WherePair] = []
    # v2 (D-086): the segment a misleading note names, which did not move
    decoy: list[WherePair] = []
    where_table: str | None = None  # for a data bug: the broken table
    where_check: str | None = None  # for a data bug: the check that should fail
    where_object: str | None = None  # for a dashboard bug or definition change: its name
    mechanism: Literal["within", "mix"] | None = None  # ratio metrics only
    why: str  # a cause id from semantic/causes.yaml, or "unknown"


class Case(BaseModel):
    id: str
    dataset: str
    split: Literal[
        "dev",
        "heldout",
        "shakeout",
        "transfer",
        "v2_shakeout",
        "v2",
        "v3_shakeout",
        "v3",
        "v4_shakeout",
        "v4",
    ]
    template: str
    seed: str  # the case's own seed; random.Random(seed) always draws the same values
    redraws: int = 0  # how many draws failed their self-check before this one
    alert: Alert
    params: dict
    labels: Labels


class ExcludedWindow(BaseModel):
    start: date
    end: date
    reason: str


class Period(BaseModel):
    name: str
    start: date
    end: date


class OrphanRule(BaseModel):
    """After facts are removed, delete rows of `table` whose `key` no parent row uses any more.

    Without this, a planted case leaves tell-tale orphans (for example a customer with no
    order) that the untouched data never has (final review, finding 2).
    """

    table: str
    key: str
    parent: str


class FactConfig(BaseModel):
    """How to remove whole facts from a view: their key columns, and the tables to delete from."""

    key: list[str]
    cascade: list[str]
    orphans: list[OrphanRule] = []


class Figure(BaseModel):
    """A number quoted about a real event, and the one SQL query that computes it our way."""

    label: str
    sql: str
    quoted: float
    unit: Literal["count", "relative", "share", "ratio"]


class EventCheck(BaseModel):
    """A real event: the alert it would raise, and the figures quoted about it."""

    name: str
    alert: Alert
    figures: list[Figure]


class EvalConfig(BaseModel):
    dataset: str
    context_seed: int
    exclude_weeks: list[ExcludedWindow] = []
    periods: list[Period] = []
    facts: dict[str, FactConfig]
    targets: dict[str, list[dict]] = {}  # template name -> dataset-specific targets
    events: list[EventCheck] = []
    dev_seed: int | None = None
    dev_plan: list[dict] = []
    heldout_seed: int | None = None  # D-073: chosen before any held-out case was drawn
    heldout_plan: list[dict] = []
    shakeout_seed: int | None = None  # D-076: throwaway cases, read for crashes only
    shakeout_plan: list[dict] = []
    transfer_seed: int | None = None  # D-076: the second dataset's sealed cases
    transfer_plan: list[dict] = []
    v2_shakeout_seed: int | None = None  # D-086: open trial cases, read by rules only
    v2_shakeout_plan: list[dict] = []
    v2_seed: int | None = None  # D-086: the sealed v2 set, chosen before it was drawn
    v2_plan: list[dict] = []
    v3_cause_columns: list[str] = []  # D-091: the columns the v3 cases plant in
    v3_shakeout_seed: int | None = None  # D-091: open trial cases
    v3_shakeout_plan: list[dict] = []
    v3_seed: int | None = None  # D-091: the sealed v3 set, chosen before it was drawn
    v3_plan: list[dict] = []
    v4_shakeout_seed: int | None = None  # D-092: open trial cases, rules only
    v4_shakeout_plan: list[dict] = []
    v4_seed: int | None = None  # D-092: the sealed v4 set, chosen before it was drawn
    v4_plan: list[dict] = []

    def excluded(self, week: date, period: AlertPeriod = WEEKLY) -> str | None:
        """The reason a week (or day, D-080) may not be planted in, or None."""
        last = period.end(week)
        for window in self.exclude_weeks:
            if week <= window.end and last >= window.start:
                return window.reason
        return None


def load_case(path: Path) -> Case:
    return Case.model_validate(yaml.safe_load(path.read_text(encoding="utf-8")))


def save_case(case: Case, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    text = yaml.safe_dump(case.model_dump(mode="json"), sort_keys=False, allow_unicode=True)
    path.write_text(text, encoding="utf-8")


def load_eval_config(path: Path) -> EvalConfig:
    return EvalConfig.model_validate(yaml.safe_load(path.read_text(encoding="utf-8")))
