"""The v3 report (D-091): who picks the columns to scan, read the way D-091 wrote it down
before the sealed run.

    uv run python -m scripts.v3_report <scores.jsonl> olist_wide

Writes evals/results/v3_olist_wide.md and copies the scores to
evals/results/v3_olist_wide_scores.jsonl. The case files give each case's planted column, and
the runner's saved records give each pick; only counts over them are printed.

  primary      on the cases with a planted segment, b1plus_pick minus b1plus_scan on where
               top 1: at least +0.10, with a 95% paired interval above 0
  hand guard   on the hand-column cases, b1plus_pick minus b1plus on where top 1: at least -0.05
  quiet guard  on the quiet weeks, b1plus_pick's false-alarm rate is at most b1plus_scan's
A met primary with a failed guard reads as a tie.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from agent import paths
from agent.record import ColumnChoice
from evals.recipes import load_case
from evals.runner import EvalResult, RunScore, eval_report
from evals.stats import paired_ci, per_case_means

ROWS = ["b1plus", "b1plus_scan", "b1plus_pick"]
AGENT = "agent_pick"  # reported only: never part of the reading
LEAD = 0.10  # the primary's bar
HAND_SLACK = -0.05  # the hand guard's bar
QUIET = "quiet_week"
HAND = "hand_column"

READINGS = {  # D-091, written before the v3 run
    "pick beats scan": "The model's pick beats scanning every shortlisted column.",
    "pick ties scan": "The model's pick does no better than scanning every shortlisted column.",
    "scan beats pick": "Scanning every shortlisted column beats the model's pick: published as a loss.",
}


def reading(primary: dict, hand_guard: float, quiet_guard: bool) -> str:
    """D-091's reading from the primary (pick minus scan, where top 1) and the two guards."""
    if primary["high"] < 0:
        return "scan beats pick"
    met = primary["mean"] >= LEAD and primary["low"] > 0
    if met and hand_guard >= HAND_SLACK and quiet_guard:
        return "pick beats scan"
    return "pick ties scan"


def _rows(scores: list[RunScore], row: str, cases: set[str]) -> list[RunScore]:
    return [s for s in scores if s.row == row and s.case_id in cases]


def _diff(scores, a: str, b: str, attr: str, cases: set[str]) -> dict:
    mine, other = (
        per_case_means(_rows(scores, a, cases), attr),
        per_case_means(_rows(scores, b, cases), attr),
    )
    common = sorted(set(mine) & set(other))
    if not common:
        return {"mean": 0.0, "low": 0.0, "high": 0.0, "n": 0}
    mean, low, high = paired_ci([mine[c] for c in common], [other[c] for c in common])
    return {"mean": mean, "low": low, "high": high, "n": len(common)}


def _rate(scores, row: str, cases: set[str]) -> float:
    means = per_case_means(_rows(scores, row, cases), "false_alarm")
    return sum(means.values()) / len(means) if means else 0.0


def _fmt(d: dict) -> str:
    return f"{d['mean']:+.2f} [{d['low']:+.2f}, {d['high']:+.2f}] over {d['n']} cases"


def report(
    scores: list[RunScore],
    families: dict[str, str],
    planted: dict[str, str] | None = None,
    picks: dict[tuple[str, int], ColumnChoice] | None = None,
) -> str:
    """The reading, its numbers, and the eval report of the three rows."""
    planted_cases = {c for c, f in families.items() if f != QUIET}
    hand_cases = {c for c, f in families.items() if f == HAND}
    quiet_cases = {c for c, f in families.items() if f == QUIET}
    primary = _diff(scores, "b1plus_pick", "b1plus_scan", "where_top1", planted_cases)
    hand = _diff(scores, "b1plus_pick", "b1plus", "where_top1", hand_cases)
    pick_alarms = _rate(scores, "b1plus_pick", quiet_cases)
    scan_alarms = _rate(scores, "b1plus_scan", quiet_cases)
    hand_met, quiet_met = hand["mean"] >= HAND_SLACK, pick_alarms <= scan_alarms
    verdict = reading(primary, hand["mean"], quiet_met)
    cost = sum(s.usd for s in scores if s.row == "b1plus_pick")
    lines = [
        "# v3: who picks the columns to scan (D-091)",
        "",
        f"Reading (D-091): {verdict}. {READINGS[verdict]}",
        "",
        (
            f"- Primary, b1plus_pick minus b1plus_scan on where top 1 (cases with a planted "
            f"segment): {_fmt(primary)}. Met if at least {LEAD:+.2f} with the interval above 0: "
            f"{'met' if primary['mean'] >= LEAD and primary['low'] > 0 else 'not met'}."
        ),
        (
            f"- Hand guard, b1plus_pick minus b1plus on where top 1 (hand-column cases): "
            f"{_fmt(hand)}. Met if at least {HAND_SLACK:+.2f}: {'met' if hand_met else 'failed'}."
        ),
        (
            f"- Quiet guard, false-alarm rate on quiet weeks: b1plus_pick {pick_alarms:.2f}, "
            f"b1plus_scan {scan_alarms:.2f}. Met if the pick's is at most the scan's: "
            f"{'met' if quiet_met else 'failed'}."
        ),
    ]
    for label, attr in (("owner", "owner_ok"), ("cause type", "cause_type_ok")):
        d = _diff(scores, "b1plus_pick", "b1plus_scan", attr, set(families))
        lines.append(f"- b1plus_pick minus b1plus_scan on {label} (every case): {_fmt(d)}.")
    scan_hand = _diff(scores, "b1plus_scan", "b1plus", "where_top1", planted_cases)
    lines.append(
        f"- b1plus_scan minus b1plus (the hand list) on where top 1, cases with a planted "
        f"segment: {_fmt(scan_hand)}."
    )
    if picks:
        on_planted = [(c, r) for c, r in picks if planted and c in planted]
        held = sum(planted[c] in picks[(c, r)].columns for c, r in on_planted)
        fell = sum(p.fallback for p in picks.values())
        lines += [
            (
                f"- The picks held the planted column in {held} of {len(on_planted)} runs on cases "
                "with a planted segment."
            ),
            f"- The pick fell back to the whole shortlist in {fell} of {len(picks)} runs.",
        ]
    lines += [
        f"- Model cost of the pick row: ${cost:.4f}.",
    ]
    rows = ROWS
    if any(s.row == AGENT for s in scores):
        rows = [*ROWS, AGENT]
        d = _diff(scores, AGENT, "b1plus_pick", "where_top1", planted_cases)
        lines.append(
            f"- Reported only, not part of the reading: {AGENT} (the agent on the model's pick, "
            f"1 run per case) minus b1plus_pick on where top 1: {_fmt(d)}."
        )
    spent = sum(s.usd for s in scores)
    lines += [
        "",
        eval_report(EvalResult(scores=scores, stopped=None, rows=rows, runs=3, spent=spent)),
    ]
    return "\n".join(lines) + "\n"


def _load(path: Path) -> list[RunScore]:
    return [
        RunScore.model_validate(json.loads(line))
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def main(argv: list[str]) -> int:
    """argv: one or more scores files (the main run, then the agent_pick run), the dataset."""
    *score_paths, dataset = argv
    scores = [s for p in score_paths for s in _load(Path(p)) if s.row in (*ROWS, AGENT)]
    cases = [load_case(p) for p in sorted((paths.repo_root() / "evals/cases/v3").glob("*.yaml"))]
    cases = [c for c in cases if c.dataset == dataset]
    families = {c.id: c.template for c in cases}
    planted = {c.id: c.labels.where[0].dimension for c in cases if c.labels.where}
    records = paths.data_dir() / "runs" / "eval" / dataset
    picks = {}
    for s in scores:
        if s.row == "b1plus_pick":
            inv = json.loads(
                (records / f"{s.case_id}_b1plus_pick_r{s.run_index}.json").read_text("utf-8")
            )
            picks[(s.case_id, s.run_index)] = ColumnChoice.model_validate(inv["columns"])
    text = report(scores, families, planted, picks)
    results = paths.repo_root() / "evals" / "results"
    (results / f"v3_{dataset}.md").write_text(text, encoding="utf-8")
    (results / f"v3_{dataset}_scores.jsonl").write_text(
        "".join(s.model_dump_json() + "\n" for s in scores), encoding="utf-8"
    )
    print(text)
    print(f"written to {results / f'v3_{dataset}.md'}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
