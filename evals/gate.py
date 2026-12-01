"""The CI gate's rules (decision D-067, gameplan section 8).

A smoke run's totals against the recorded baseline: the gate fails when evidence validity
drops below 1.0, false causes rise by more than one case, correct cause types fall by
more than two, or the mean cost rises by more than 30%.
"""

from pydantic import BaseModel


class GateResult(BaseModel):
    passed: bool
    reasons: list[str]


def gate(run: dict, baseline: dict) -> GateResult:
    """`run` and `baseline`: cause_type_ok and false_cause (counts), mean_usd, validity."""
    reasons = []
    if run["validity"] < 1.0:
        reasons.append(f"evidence validity {run['validity']:.2f} is below 1.00")
    if run["false_cause"] > baseline["false_cause"] + 1:
        reasons.append(f"false causes rose from {baseline['false_cause']} to {run['false_cause']}")
    if run["cause_type_ok"] < baseline["cause_type_ok"] - 2:
        reasons.append(
            f"right cause types fell from {baseline['cause_type_ok']} to {run['cause_type_ok']}"
        )
    if run["mean_usd"] > 1.3 * baseline["mean_usd"]:
        reasons.append(f"mean cost rose from ${baseline['mean_usd']:.4f} to ${run['mean_usd']:.4f}")
    return GateResult(passed=not reasons, reasons=reasons)
