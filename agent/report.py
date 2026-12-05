"""The one-page report, and the saved run (decision D-021).

render_report only formats values that are already in the record. It computes
nothing, so every number a reader sees is a field in the saved JSON, next to
the SQL that produced it. Plain ASCII, so it prints anywhere.
"""

from pathlib import Path

from agent.period import WEEKLY, Period
from agent.record import BaselineResult, Investigation

VERDICTS = {
    "pipeline_data_bug": "pipeline / data bug -- the number is wrong",
    "dashboard_logic_bug": "dashboard logic bug -- the number is wrong",
    "definition_change": "definition change -- the number now means something new",
    "internal_business_change": (
        "internal business change -- the number is right and something changed"
    ),
    "external_event": "external event -- the number is right and something changed",
    "no_real_change": "no real change -- the alert can be closed",
    None: "too little history to judge",
}


def _value(x: float | None, b: BaselineResult) -> str:
    if x is None:
        return "n/a"
    if b.change_as == "points":
        return f"{x:.1%}"
    return f"{x:,.0f}" if abs(x) >= 100 or x == int(x) else f"{x:,.1f}"


def _change(x: float | None, b: BaselineResult) -> str:
    if x is None:
        return "n/a"
    if b.change_as == "points":
        return f"{x * 100:+.1f} points"
    return f"{x:+.1%}"


def _baseline_lines(b: BaselineResult | None, period: Period) -> list[str]:
    if b is None:
        return ["   not run"]
    first = (
        f"   {period.t('report_now')} {_value(b.value, b)}   baseline {_value(b.baseline, b)} "
        f"({period.t('report_median')})   change {_change(b.change, b)}"
    )
    lines = [first]
    if b.status == "too_little_history":
        lines.append(f"   Too little history to judge: {period.t('report_usable', n=b.n_history)}.")
        return lines
    where = "outside" if b.status == "moved" else "inside"
    distance = f", {b.distance:.1f} spreads from the centre" if b.distance is not None else ""
    lines.append(
        f"   Normal range {_change(b.low, b)} to {_change(b.high, b)} "
        f"({period.t('report_from', n=b.n_history)}): {where} it{distance}"
    )
    return lines


OBJECT_KIND = {"dashboard_logic_bug": "dashboard", "definition_change": "metric"}
ABSTAIN = "I don't know: confidence is too low to name a cause; two candidate owners below"


def verdict_line(inv: Investigation) -> str:
    c = inv.classification
    if c is not None and c.rule == "abstain":
        return ABSTAIN
    return VERDICTS[c.cause_type if c else None]


def _edit(inv: Investigation):
    """The reviewer's correction, when the report was edited (F-035)."""
    r = inv.review
    return r if r is not None and r.action == "edit" else None


def _who(inv: Investigation) -> str:
    if inv.adjudication is not None:
        return "agent: the model planned, code computed every number"
    if inv.hypotheses or inv.loop_steps:
        return "agent without its adjudicator (ablation)"
    return "B1: statistics only, no model"


def render_report(inv: Investigation, period: Period = WEEKLY) -> str:
    a = inv.alert
    when = period.t("report_when", start=a.week_start, end=period.end(a.week_start))
    edit = _edit(inv)  # F-035: an edited report states the reviewer's decision, not ours
    out = [
        f"SHERLOG investigation report  ({_who(inv)})",
        f"Metric: {a.metric}   {when}   Dataset: {inv.dataset}",
        "",
        f"VERDICT: {VERDICTS[edit.cause_type] if edit else verdict_line(inv)}",
    ]
    c = inv.classification
    if edit:
        if edit.object:
            out.append(f"   affected {OBJECT_KIND.get(edit.cause_type, 'table')}: {edit.object}")
        out.append(f"   corrected by the reviewer: {edit.reason}")
        out.append(f"   Sherlog's own verdict was: {verdict_line(inv)}")
        out.append("   sections 1 to 4 below are Sherlog's own evidence, unchanged")
    elif c and c.object:
        out.append(f"   affected {OBJECT_KIND.get(c.cause_type, 'table')}: {c.object}")
    if inv.stop_reason and inv.stop_reason != "finished":
        out.append(f"   the investigation stopped early: {inv.stop_reason}")
    if inv.adjudication is not None:
        adj = inv.adjudication
        label = "Sherlog's confidence in its own verdict" if edit else "confidence"
        out.append(f"   {label}: {adj.confidence} ({'; '.join(adj.reasons)})")
    cal = inv.calibration
    if not edit and cal is not None and cal.shown and cal.p is not None:  # D-092
        out.append(f"   chance this is right: {cal.p:.2f} (computed by code from its own checks)")
        if cal.inconclusive:
            out.append("   inconclusive: this answer is more likely wrong than right")

    out += ["", "1. Did it move?", *_baseline_lines(inv.baseline, period)]

    out += ["", "2. Is the data healthy?"]
    if not inv.checks:
        out.append("   no checks ran")
    for c in inv.checks:
        mark = "pass" if c.passed else "FAIL"
        out.append(f"   [{mark}] {c.check:<13} {c.pipeline or c.table:<22} {c.detail}")

    out += ["", "3. Where did it move?"]
    att = inv.attribution
    if att is None:
        out.append("   not looked at: the number did not clearly move")
    elif not att.ranked:
        out.append(f"   no single segment stands out{f' ({att.note})' if att.note else ''}")
    else:
        out.append(f"   (shares of the change against {period.t('report_shares')})")
        for n, item in enumerate(att.ranked[:3], start=1):
            out.append(
                f"   {n}. {item.dimension} = {item.segment}   "
                f"explains {item.explained_share:.1%} of the change"
            )
        if att.note:
            out.append(f"   note: {att.note}")

    out += ["", "4. What changed recently?  (possibly related; simulated change log)"]
    if not inv.changes:
        out.append("   nothing touching this metric's tables or pipelines")
    for h in inv.changes:
        out.append(f"   {h.id}  {h.date}  {h.kind:<17} {h.object}  {h.summary} ({h.team})")

    out += ["", "5. Who should act?"]
    r = inv.routing
    if edit:
        out.append(f"   {', '.join(edit.owners) if edit.owners else 'nobody'}")
        out.append(f"   why: the reviewer's correction ({edit.reason})")
        if r is not None:
            own = ", ".join(r.owners) if r.owners else "nobody"
            out.append(f"   Sherlog's own routing was: {own}")
    elif r is None:
        out.append("   not decided")
    else:
        out.append(f"   {', '.join(r.owners) if r.owners else 'nobody'}")
        out.append(f"   why: {r.reason}")

    out += [
        "",
        "The change log, pipeline log and owners are simulated for this project.",
        "Every number above is in the saved run file with the SQL that produced it.",
    ]
    return "\n".join(out) + "\n"


def save_run(inv: Investigation, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(inv.model_dump_json(indent=2), encoding="utf-8")
