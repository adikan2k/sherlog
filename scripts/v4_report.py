"""The v4 report (D-092): the confidence number against the three levels, D-087's blind
test and the quiet weeks. Every rule here was written before any v4 case existed.

    python -m scripts.v4_report SCORES_ARM_A SCORES_ARM_B DATASET

Arm A is the agent (and B1+) at the v4-freeze tag; arm B is the agent with D-087's change
re-applied, replayed from the reply cache. Families come from each score's template.
"""

from __future__ import annotations

import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

import yaml

from agent import paths
from agent.calibrate import INCONCLUSIVE, Calibrator, load_calibration
from evals.calibration_fit import accuracy_at, calibration_error, reliability, right
from evals.generate import QUIET_TEMPLATES
from evals.runner import RunScore, family
from evals.stats import bootstrap_ci
from scripts.v2_extra import owner_by_top_segment

GUARD = 0.10
AGENT = "agent"
RULES = "b1plus"
COVERAGES = (1.0, 0.8, 0.6)
READINGS = {
    "beats": "The number beats the levels.",
    "uncalibrated": "The number ranks better but is not calibrated.",
    "ties": "The number ties the levels.",
    "loses": "The levels beat the number.",
}


def reading(primary: tuple[float, float, float], ece: float) -> str:
    """D-092's reading: the primary's interval, then the guard."""
    _, low, high = primary
    if high < 0:
        return READINGS["loses"]
    if low > 0:
        return READINGS["beats"] if ece <= GUARD else READINGS["uncalibrated"]
    return READINGS["ties"]


def _claims(scores: list[RunScore]) -> list[RunScore]:
    """Agent runs with a claim and a number: not abstained, p and a level present."""
    return [
        s for s in scores if s.row == AGENT and not s.abstained and s.p is not None and s.confidence
    ]


def primary(scores: list[RunScore], level_rates: dict[str, float]) -> tuple[float, float, float]:
    """Per case, mean (level rate - right)^2 minus mean (p - right)^2; its interval."""
    by_case: dict[str, list[float]] = defaultdict(list)
    for s in _claims(scores):
        y = int(right(s))
        rate = level_rates.get(s.confidence, 0.0)
        by_case[s.case_id].append((rate - y) ** 2 - (s.p - y) ** 2)
    return bootstrap_ci([sum(v) / len(v) for v in by_case.values()])


def ece(scores: list[RunScore]) -> float:
    runs = _claims(scores)
    return calibration_error([s.p for s in runs], [int(right(s)) for s in runs])


def d087_reading(a: list[RunScore], b: list[RunScore], owners: dict[str, str]) -> tuple[str, dict]:
    """D-087's rule, as written: owner counted by the report's top segment in both arms;
    keep only if runs going right to wrong on owner or where are no more than runs going
    wrong to right, and no family loses more than one run."""
    a = {
        (s.case_id, s.run_index): s
        for s in owner_by_top_segment([s for s in a if s.row == AGENT], owners)
    }
    b = {
        (s.case_id, s.run_index): s
        for s in owner_by_top_segment([s for s in b if s.row == AGENT], owners)
    }
    gained = lost = 0
    family_lost: Counter[str] = Counter()
    for key in sorted(a.keys() & b.keys()):
        old, new = a[key], b[key]
        pairs = [(old.owner_ok, new.owner_ok), (old.where_top1, new.where_top1)]
        if any(o and not n for o, n in pairs):
            lost += 1
            family_lost[family(old.template, old.label_cause)] += 1
        if any(n and not o for o, n in pairs):
            gained += 1
    keep = lost <= gained and all(n <= 1 for n in family_lost.values())
    counts = {
        "gained": gained,
        "lost": lost,
        "family_lost": dict(family_lost),
        "paired": len(a.keys() & b.keys()),
    }
    return ("keep D-087" if keep else "revert D-087"), counts


def quiet_rates(scores: list[RunScore], row: str) -> tuple[float, float, float]:
    """The false-alarm rate on the quiet weeks (any cause named), per case, with its
    interval."""
    by_case: dict[str, list[float]] = defaultdict(list)
    for s in scores:
        if s.row == row and s.template in QUIET_TEMPLATES:
            by_case[s.case_id].append(float(bool(s.false_alarm)))
    return bootstrap_ci([sum(v) / len(v) for v in by_case.values()])


def _fmt(t: tuple[float, float, float]) -> str:
    return f"{t[0]:+.3f} [{t[1]:+.3f}, {t[2]:+.3f}]"


def _calibration_block(name: str, scores: list[RunScore], rates: dict[str, float]) -> list[str]:
    runs = _claims(scores)
    agent = [s for s in scores if s.row == AGENT]
    if not runs:
        return [f"## The number on {name}", "", "No run carries a number.", ""]
    ps, ys = [s.p for s in runs], [int(right(s)) for s in runs]
    prim, e = primary(scores, rates), ece(scores)
    lines = [
        f"## The number on {name}",
        "",
        f"- Primary (levels' Brier minus the number's, per case): {_fmt(prim)}.",
        (
            f"- Guard (calibration error, at most {GUARD:.2f}): {e:.3f}, "
            f"{'met' if e <= GUARD else 'failed'}."
        ),
        f"- Reading: {reading(prim, e)}",
        f"- Runs with a claim and a number: {len(runs)} of {len(agent)}; right {sum(ys)}.",
        "",
        "Reliability (mean p, share right, runs):",
        "",
        "| mean p | share right | runs |",
        "|---|---|---|",
        *[f"| {mp:.2f} | {hit:.2f} | {n} |" for mp, hit, n in reliability(ps, ys)],
        "",
        "Accuracy at coverage (abstentions are never covered):",
        "",
        "| answers kept | by the number | by the levels |",
        "|---|---|---|",
    ]
    all_p = [s.p if s in runs else None for s in agent]
    all_y = [int(right(s)) for s in agent]
    for c in COVERAGES:
        acc = accuracy_at(all_p, all_y, c)
        lines.append(f"| {c:.0%} | {'n/a' if acc is None else f'{acc:.2f}'} | |")
    for label, levels in (("high only", ("high",)), ("high or medium", ("high", "medium"))):
        kept = [s for s in runs if s.confidence in levels]
        share = len(kept) / len(agent) if agent else 0.0
        acc = sum(right(s) for s in kept) / len(kept) if kept else float("nan")
        lines.append(f"| {share:.0%} ({label}) | | {acc:.2f} |")
    low = [s for s in runs if s.p < INCONCLUSIVE]
    rest = [s for s in runs if s.p >= INCONCLUSIVE]
    lines += [
        "",
        (
            f"Under {INCONCLUSIVE} (would read inconclusive): {len(low)} of {len(runs)} runs; "
            f"the rest are right {sum(right(s) for s in rest) / max(1, len(rest)):.2f} "
            f"of the time, those under it {sum(right(s) for s in low) / max(1, len(low)):.2f}."
        ),
        "",
        "| family | runs | mean p | share right |",
        "|---|---|---|---|",
    ]
    fams: dict[str, list[RunScore]] = defaultdict(list)
    for s in runs:
        fams[family(s.template, s.label_cause)].append(s)
    for f, ss in fams.items():
        lines.append(
            f"| {f} | {len(ss)} | {sum(s.p for s in ss) / len(ss):.2f} | "
            f"{sum(right(s) for s in ss) / len(ss):.2f} |"
        )
    return [*lines, ""]


def _answers_row(name: str, scores: list[RunScore], owners: dict[str, str]) -> str:
    runs = [s for s in scores if s.row == AGENT]
    recount = owner_by_top_segment(runs, owners)
    n = max(1, len(runs))
    return (
        f"| {name} | {sum(s.where_top1 for s in runs) / n:.2f} | "
        f"{sum(s.owner_ok for s in runs) / n:.2f} | {sum(s.owner_ok for s in recount) / n:.2f} |"
    )


def report(
    scores_a: list[RunScore],
    scores_b: list[RunScore],
    level_rates: dict[str, float],
    owners: dict[str, str],
) -> str:
    prim, e = primary(scores_a, level_rates), ece(scores_a) if _claims(scores_a) else 1.0
    verdict, counts = d087_reading(scores_a, scores_b, owners)
    both = reading(prim, e) == READINGS["beats"] and verdict == "keep D-087"
    b_ok = reading(primary(scores_b, level_rates), ece(scores_b) if _claims(scores_b) else 1.0)
    lines = [
        "# v4: the confidence number, D-087's blind test, the quiet weeks (D-092)",
        "",
        f"Reading (D-092): {reading(prim, e)}",
        f"D-087 (its own rule): {verdict}.",
    ]
    if both:
        shown = b_ok == READINGS["beats"]
        lines.append(
            "Both kept: the number is shown only if arm B also meets the primary and the "
            f"guard. Arm B: {b_ok} So the number is {'shown' if shown else 'not shown'}."
        )
    lines += [
        "",
        (
            f"Level rates from the open fit: medium {level_rates.get('medium', 0):.2f}, "
            f"high {level_rates.get('high', 0):.2f}."
        ),
        "",
        *_calibration_block("arm A (the agent at v4-freeze; the reading)", scores_a, level_rates),
        *_calibration_block("arm B (D-087 re-applied; reported)", scores_b, level_rates),
        "## The agent's answers in each arm (mean over runs)",
        "",
        "| arm | where top 1 | owner, as scored | owner, by the report's top segment |",
        "|---|---|---|---|",
        _answers_row("arm A", scores_a, owners),
        _answers_row("arm B", scores_b, owners),
        "",
        "## Quiet weeks (reported, not targeted)",
        "",
        "| row | false-alarm rate [95% interval] |",
        "|---|---|",
    ]
    for row in (AGENT, RULES):
        if any(s.row == row and s.template in QUIET_TEMPLATES for s in scores_a):
            m, lo, hi = quiet_rates(scores_a, row)
            lines.append(f"| {row} | {m:.2f} [{lo:.2f}, {hi:.2f}] |")
    lines += [
        "",
        "## D-087's blind test (owner counted by the report's top segment in both arms)",
        "",
        (
            f"- Paired runs: {counts['paired']}; wrong to right: {counts['gained']}; "
            f"right to wrong: {counts['lost']}."
        ),
        f"- Runs lost by family: {counts['family_lost'] or 'none'}.",
        f"- Verdict: {verdict}.",
    ]
    return "\n".join(lines) + "\n"


def _load(path: Path) -> list[RunScore]:
    return [
        RunScore.model_validate(json.loads(line))
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


FROZEN = paths.repo_root() / "evals" / "results" / "v4_frozen_calibration.yaml"


def frozen_rates(path: Path = FROZEN) -> dict[str, float]:
    """The level rates frozen at v4-freeze, from the copy committed with the results: D-092
    removes semantic/<dataset>/calibration.yaml when the number is not shown, and a fresh
    clone has no tag to read it from (final review)."""
    return Calibrator.model_validate(yaml.safe_load(path.read_text(encoding="utf-8"))).level_rates


def main(argv: list[str]) -> int:
    path_a, path_b, dataset = argv
    owners = yaml.safe_load(
        (paths.context_src_dir(dataset) / "owners.yaml").read_text(encoding="utf-8")
    )["dimensions"]
    cal = load_calibration(dataset)
    rates = cal.level_rates if cal else frozen_rates()
    print(report(_load(Path(path_a)), _load(Path(path_b)), rates, owners), end="")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
