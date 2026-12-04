"""The confidence number code computes (D-092).

After `draft`, code reads its own record and turns six checks into features, each
saying how well the evidence backs the answer the report gives:

- own_test     the answer's own code test passed (put-it-back on its top segment,
               a failed check on its table, the dashboard mismatch, the new
               definition, the total inside its band)
- rivals       other segments that could explain it as well (capped at MAX_RIVALS)
- rules_agree  the rules' answer in the same record says the same
- note_backed  the lead hypothesis rests on a business entry in the window
- strength     D-036's strong measure as a number (capped at MAX_STRENGTH)
- level_high   D-036 said high

With coefficients fitted on open cases and frozen (semantic/<dataset>/calibration.yaml),
p = sigmoid(intercept + sum of coef x feature). No word of the model's goes in, and p
never changes the answer: the report prints it only when the file says `shown`.
"""

import math
from pathlib import Path

import yaml
from pydantic import BaseModel

from agent import paths
from agent.adjudicate import STRONG_DISTANCE, STRONG_SHARE
from agent.context import RunContext
from agent.record import Answer, Calibration, Investigation
from agent.restore import restore
from agent.verdicts import _announced

FEATURES = ("own_test", "rivals", "rules_agree", "note_backed", "strength", "level_high")
INCONCLUSIVE = 0.5  # below this the answer is more likely wrong than right
MAX_RIVALS = 3
MAX_STRENGTH = 2.0
RIVAL_SHARE = 0.5
FILE = "calibration.yaml"
SEGMENT_CAUSES = ("internal_business_change", "external_event")
OWN_TEST = {"explains": 1.0, "explains_part": 0.5}


class Calibrator(BaseModel):
    """Frozen coefficients for one dataset, and the levels' hit rates on the same runs."""

    intercept: float
    coefs: dict[str, float]
    l2: float
    level_rates: dict[str, float]  # "medium" and "high" -> share right on the fitting runs
    shown: bool = False
    fitted_on: list[str]
    cases: int
    runs: int


def _kind(answer: Answer) -> str:
    if answer.cause_type in SEGMENT_CAUSES and answer.pairs:
        return "segment"
    return {
        "pipeline_data_bug": "data",
        "dashboard_logic_bug": "dashboard",
        "definition_change": "definition",
        "no_real_change": "none",
    }.get(answer.cause_type, "other")


def _own_test(inv: Investigation, ctx: RunContext, kind: str) -> float:
    a = inv.answer
    if kind == "segment":
        result, _ = restore(ctx, inv, [a.pairs[0]])
        return OWN_TEST.get(result.verdict, 0.0)
    if kind == "data":
        return float(any(not c.passed and c.table == a.object for c in inv.checks))
    if kind == "dashboard":
        return float(bool(inv.reconcile and inv.reconcile.mismatch))
    if kind == "definition":
        r = inv.rules_answer
        return float(r is not None and r.cause_type == "definition_change")
    if kind == "none":
        return float(inv.baseline is not None and inv.baseline.status == "no_real_change")
    return 0.0


def _rivals(inv: Investigation, kind: str) -> float:
    if kind == "segment":
        top = inv.answer.pairs[0]
        ranked = inv.attribution.ranked if inv.attribution else []
        n = sum(r.explained_share >= RIVAL_SHARE and r.dimension != top.dimension for r in ranked)
    elif kind == "none":
        n = sum(f.flagged for f in (inv.scan.findings if inv.scan else []))
    else:
        n = 0
    return float(min(MAX_RIVALS, n))


def _rules_agree(inv: Investigation, kind: str) -> float:
    a, r = inv.answer, inv.rules_answer
    if r is None or r.cause_type != a.cause_type:
        return 0.0
    if kind in ("data", "dashboard", "definition"):
        return float(r.object == a.object)
    return float(r.pairs[:1] == a.pairs[:1])


def _note_backed(inv: Investigation) -> float:
    top = inv.answer.pairs[:1]
    return float(
        any(
            h.label == "supported" and h.pairs[:1] == top and _announced(h, inv)
            for h in inv.hypotheses
        )
    )


def _strength(inv: Investigation, kind: str) -> float:
    if kind != "segment":
        return 1.0
    top = inv.answer.pairs[0]
    pair = (top.dimension, top.segment)
    distance = max(
        (
            abs(f.distance)
            for f in (inv.scan.findings if inv.scan else [])
            if (f.dimension, f.segment) == pair and f.distance is not None
        ),
        default=0.0,
    )
    share = max(
        (
            r.explained_share
            for r in (inv.attribution.ranked if inv.attribution else [])
            if (r.dimension, r.segment) == pair
        ),
        default=0.0,
    )
    return min(MAX_STRENGTH, max(distance / STRONG_DISTANCE, share / STRONG_SHARE))


def features(inv: Investigation, ctx: RunContext) -> dict[str, float] | None:
    """The six features, or None when there is no adjudicated claim to judge."""
    if inv.adjudication is None or inv.answer is None or inv.answer.cause_type is None:
        return None
    kind = _kind(inv.answer)
    return {
        "own_test": _own_test(inv, ctx, kind),
        "rivals": _rivals(inv, kind),
        "rules_agree": _rules_agree(inv, kind),
        "note_backed": _note_backed(inv),
        "strength": _strength(inv, kind),
        "level_high": float(inv.adjudication.confidence == "high"),
    }


def probability(cal: Calibrator, x: dict[str, float]) -> float:
    z = cal.intercept + sum(cal.coefs.get(name, 0.0) * x[name] for name in FEATURES)
    return 1.0 / (1.0 + math.exp(-z))


def load_calibration(dataset: str, folder: Path | None = None) -> Calibrator | None:
    path = (folder or paths.dataset_dir(dataset)) / FILE
    if not path.is_file():
        return None
    return Calibrator.model_validate(yaml.safe_load(path.read_text(encoding="utf-8")))


def calibrate(inv: Investigation, ctx: RunContext, cal: Calibrator | None) -> Investigation:
    """The record with its calibration set; the answer is never touched."""
    x = features(inv, ctx)
    if x is None:
        return inv
    if cal is None:
        record = Calibration(features=x, p=None, inconclusive=None)
    else:
        p = probability(cal, x)
        record = Calibration(features=x, p=p, inconclusive=p < INCONCLUSIVE, shown=cal.shown)
    return inv.model_copy(update={"calibration": record})
