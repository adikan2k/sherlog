"""The v2 report's two extra tables (D-086), from the run's saved per-run scores.

    uv run python -m scripts.v2_extra evals/results/v2_olist_scores.jsonl olist

1. The noticed/missed split (written into D-086 before the run): owner correct on the cases
   with a planted segment, split by whether B1+ named a cause.
2. Owner by the top segment (found after the run, F-029): the agent routes to the first
   supported hypothesis, while its report's top segment is the smallest one that explains.
   This recounts owner as wrong wherever the routed team is not the top segment's team.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import yaml

from agent import paths
from evals.runner import RunScore, noticed_split
from evals.stats import paired_ci, per_case_means

ROWS = ("agent", "cascade", "b0")


def owner_by_top_segment(scores: list, owners: dict[str, str]) -> list:
    """Each score, with owner marked wrong when the routed team is not the team of the
    answer's top segment."""
    out = []
    for s in scores:
        where = s.b1_where or ""
        top_team = owners.get(where.split(" = ")[0]) if " = " in where else None
        if top_team and s.b1_owners and top_team != s.b1_owners[0]:
            s = s.model_copy(update={"owner_ok": False})
        out.append(s)
    return out


def report(scores: list, owners: dict[str, str]) -> str:
    lines = ["# v2: two extra tables (D-086, F-029)", ""]
    lines += ["## Owner, split by whether B1+ noticed the change", ""]
    for row in ROWS:
        lines += [f"**{row}**", "", *noticed_split(scores, row), ""]
    lines += ["## Owner if it followed the report's top segment (F-029)", ""]
    lines += ["| row | owner | vs b1plus [95% interval] |", "|---|---|---|"]
    base = per_case_means([s for s in scores if s.row == "b1plus"], "owner_ok")
    for row in ("agent", "cascade"):
        mine = owner_by_top_segment([s for s in scores if s.row == row], owners)
        a = per_case_means(mine, "owner_ok")
        common = sorted(set(a) & set(base))
        diff, low, high = paired_ci([a[c] for c in common], [base[c] for c in common])
        mean = sum(a[c] for c in common) / len(common)
        lines.append(f"| {row} | {mean:.2f} | {diff:+.2f} [{low:+.2f}, {high:+.2f}] |")
    return "\n".join(lines) + "\n"


def main(argv: list[str]) -> int:
    path = Path(argv[0])
    scores = [
        RunScore.model_validate(json.loads(line))
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    dataset = argv[1]
    owners = yaml.safe_load(
        (paths.context_src_dir(dataset) / "owners.yaml").read_text(encoding="utf-8")
    )["dimensions"]
    text = report(scores, owners)
    out = path.with_name(path.name.replace("_scores.jsonl", "_extra.md"))
    out.write_text(text, encoding="utf-8")
    print(text)
    print(f"written to {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
