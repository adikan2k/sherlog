"""Validity with its counts (D-093).

    python -m scripts.validity_counts --out evals/results/validity_counts.md
        --run LABEL SCORES [RECORDS] [--run ...]

SCORES is a saved eval run's per-run scores (one JSON object per line). RECORDS, where the
run's records were kept, is the folder holding <case>_agent_r<i>.json. Only the agent row
is counted. A run has a validity score only if it cited evidence under a supported cause;
the rest are listed by what they answered.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

from evals.runner import RunScore


@dataclass
class Counts:
    runs: int  # the agent row's runs
    cited: int  # of them, the runs with a validity score
    lowest: float | None  # the lowest of those scores
    uncited: dict[str, int]  # what the other runs answered
    evidence: int | None  # evidence items re-run, where the records were kept
    matched: int | None  # of them, the ones that re-ran to the stored numbers


def counts(scores: list[RunScore], records: Path | None = None) -> Counts:
    runs = [s for s in scores if s.row == "agent"]
    scored = [s.validity for s in runs if s.validity is not None]
    uncited = Counter(
        "abstained" if s.abstained else str(s.b1_cause) for s in runs if s.validity is None
    )
    evidence = matched = None
    if records is not None:
        evidence = matched = 0
        for s in runs:
            file = records / f"{s.case_id}_agent_r{s.run_index}.json"
            if not file.is_file():
                continue
            adjudication = json.loads(file.read_text(encoding="utf-8")).get("adjudication") or {}
            rerun = adjudication.get("rerun") or {}
            evidence += len(rerun)
            matched += sum(rerun.values())
    return Counts(
        runs=len(runs),
        cited=len(scored),
        lowest=min(scored) if scored else None,
        uncited=dict(uncited),
        evidence=evidence,
        matched=matched,
    )


def _n(x: int | None) -> str:
    return "n/a" if x is None else f"{x:,}"


def report(rows: list[tuple[str, Counts]]) -> str:
    lines = [
        "# Validity, with its counts (D-093)",
        "",
        "Validity is the share of an agent run's cited evidence that re-ran to the stored",
        "numbers. Only a run that cited evidence under a supported cause has a score; the",
        "published figure is the mean over those runs. It is a guard against citing a number",
        "code did not compute, not a measure of the answer being right.",
        "",
        (
            "| run | agent runs | cited evidence | lowest validity | evidence re-run | matched "
            "| the runs that cited nothing answered |"
        ),
        "|---|---|---|---|---|---|---|",
    ]
    for label, c in rows:
        lowest = "n/a" if c.lowest is None else f"{c.lowest:.2f}"
        rest = ", ".join(f"{k.replace('_', ' ')} {v}" for k, v in sorted(c.uncited.items()))
        lines.append(
            f"| {label} | {c.runs:,} | {c.cited:,} | {lowest} | {_n(c.evidence)} "
            f"| {_n(c.matched)} | {rest or 'none'} |"
        )
    lines += [
        "",
        "- Evidence counts are n/a where a run's records were not kept, only its scores.",
        "- A published run that is not listed has no saved per-run scores.",
    ]
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--run", nargs="+", action="append", required=True, metavar="ARG")
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args(argv)
    rows = []
    for label, scores_file, *rest in args.run:
        text = Path(scores_file).read_text(encoding="utf-8")
        scores = [RunScore.model_validate(json.loads(x)) for x in text.splitlines() if x.strip()]
        rows.append((label, counts(scores, Path(rest[0]) if rest else None)))
    text = report(rows)
    args.out.write_text(text, encoding="utf-8")
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
