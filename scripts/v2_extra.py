"""The v2 report's extra tables (D-086), from the run's saved per-run scores.

    uv run python -m scripts.v2_extra evals/results/v2_olist_scores.jsonl olist

1. The noticed/missed split (written into D-086 before the run): owner correct on the cases
   with a planted segment, split by whether B1+ named a cause.
2. Owner counted by the report's top segment (found after the run, F-029): the agent routes
   to the first supported hypothesis, while its report's top segment is the smallest one that
   explains. This counts a right owner as wrong wherever the routed team is not the top
   segment's team. It never credits the reverse; the run had no such case.
3. The split again, under that count (the final review, finding C1).
4. Named a wrong cause on the decoy and quiet cases (the final review, finding I1): `misled`
   as the spec words it, counting only an answer that names a cause, so a missed change on a
   decoy is not "misled by the note".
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
WRONG_ROWS = ("agent", "cascade", "b1plus", "b0")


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


def named_wrong(s) -> bool | None:
    """On a decoy or quiet case, a named cause that misled; None on other cases."""
    if s.misled is None:
        return None
    return s.misled and s.b1_cause not in (None, "no_real_change")


def _recounted(scores: list, owners: dict[str, str]) -> list:
    """Every score, the agent's recounted by its report's top segment (F-029)."""
    rest = [s for s in scores if s.row != "agent"]
    return rest + owner_by_top_segment([s for s in scores if s.row == "agent"], owners)


def _wrong_means(scores: list, row: str) -> dict[str, float]:
    runs: dict[str, list[float]] = {}
    for s in scores:
        value = named_wrong(s) if s.row == row else None
        if value is not None:
            runs.setdefault(s.case_id, []).append(float(value))
    return {c: sum(v) / len(v) for c, v in runs.items()}


def _against_b1plus(mine: dict[str, float], base: dict[str, float]) -> str:
    common = sorted(set(mine) & set(base))
    if not common:
        return "n/a | n/a"
    diff, low, high = paired_ci([mine[c] for c in common], [base[c] for c in common])
    mean = sum(mine[c] for c in common) / len(common)
    return f"{mean:.2f} | {diff:+.2f} [{low:+.2f}, {high:+.2f}]"


def report(scores: list, owners: dict[str, str]) -> str:
    lines = ["# v2: extra tables (D-086, F-029, the final review)", ""]
    lines += ["## Owner, split by whether B1+ noticed the change", ""]
    for row in ROWS:
        lines += [f"**{row}**", "", *noticed_split(scores, row), ""]
    lines += ["## Owner counted by the report's top segment (F-029)", ""]
    lines += ["| row | owner | vs b1plus [95% interval] |", "|---|---|---|"]
    base = per_case_means([s for s in scores if s.row == "b1plus"], "owner_ok")
    for row in ("agent", "cascade"):
        mine = per_case_means(
            owner_by_top_segment([s for s in scores if s.row == row], owners), "owner_ok"
        )
        lines.append(f"| {row} | {_against_b1plus(mine, base)} |")
    lines += ["", "## Owner split, counted by the report's top segment (F-029)", ""]
    lines += [*noticed_split(_recounted(scores, owners), "agent"), ""]
    lines += ["## Named a wrong cause on decoy and quiet cases", ""]
    lines += ["| row | named a wrong cause | vs b1plus [95% interval] |", "|---|---|---|"]
    wrong_base = _wrong_means(scores, "b1plus")
    for row in WRONG_ROWS:
        lines.append(f"| {row} | {_against_b1plus(_wrong_means(scores, row), wrong_base)} |")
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
