"""The free-SQL row's v2 report (D-088): its one run, joined with the saved v2 scores.

    uv run python -m scripts.free_sql_v2 <free_sql scores.jsonl> olist

Writes evals/results/v2_free_sql.md and copies the new scores to
evals/results/v2_free_sql_scores.jsonl. The other rows are not re-run: their scores come from
evals/results/v2_olist_scores.jsonl, the v2 run of D-086.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import yaml

from agent import paths
from evals.runner import EvalResult, RunScore, eval_report
from evals.stats import paired_ci, per_case_means
from scripts.v2_extra import _against_b1plus, _wrong_means, owner_by_top_segment

ROWS = ["b1plus", "b0", "agent", "cascade", "free_sql"]
SAVED = Path("evals/results/v2_olist_scores.jsonl")


def _load(path: Path) -> list[RunScore]:
    return [
        RunScore.model_validate(json.loads(line))
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def _paired(mine: dict[str, float], other: dict[str, float]) -> str:
    common = sorted(set(mine) & set(other))
    if not common:
        return "n/a | n/a"
    diff, low, high = paired_ci([mine[c] for c in common], [other[c] for c in common])
    mean = sum(other[c] for c in common) / len(common)
    return f"{mean:.2f} | {diff:+.2f} [{low:+.2f}, {high:+.2f}]"


def report(saved: list[RunScore], new: list[RunScore], owners: dict[str, str]) -> str:
    if any(s.row != "free_sql" for s in new):
        raise ValueError("the new scores must all be free_sql's")
    scores = [s for s in saved if s.row in ROWS] + new
    lines = [
        "# v2: the free-SQL baseline (D-088)",
        "",
        (
            "One run of the free_sql row (3 runs per case), joined with the saved scores of the v2 "
            "run (D-086). It is a new row, not a re-run: the other rows' numbers are those "
            "published in `evals/results/v2_olist.md`."
        ),
        "",
        eval_report(
            EvalResult(
                scores=scores, stopped=None, rows=ROWS, runs=3, spent=sum(s.usd for s in new)
            )
        ),
        "## Owner: free_sql against the agent counted by the report's top segment (F-029)",
        "",
        "| row | owner | free_sql minus this row [95% interval] |",
        "|---|---|---|",
    ]
    mine = per_case_means(new, "owner_ok")
    agent = [s for s in saved if s.row == "agent"]
    for name, rows in (
        ("agent, as scored", agent),
        ("agent, by its top segment", owner_by_top_segment(agent, owners)),
    ):
        lines.append(f"| {name} | {_paired(mine, per_case_means(rows, 'owner_ok'))} |")
    lines += [
        "",
        "## Named a wrong cause on decoy and quiet cases",
        "",
        "| row | named a wrong cause | vs b1plus [95% interval] |",
        "|---|---|---|",
    ]
    base = _wrong_means(scores, "b1plus")
    for row in ("free_sql", "agent", "b0", "b1plus"):
        lines.append(f"| {row} | {_against_b1plus(_wrong_means(scores, row), base)} |")
    lines += [
        "",
        "## Validity",
        "",
        (
            "free_sql's validity is B0's measure: its typed numbers against what it was shown (the "
            "move and the rows of its queries). The agent's validity is not the same measure: the "
            "share of cited evidence that matched when the adjudicator re-ran it. Compare free_sql "
            "with B0, not with the agent."
        ),
    ]
    return "\n".join(lines) + "\n"


def main(argv: list[str]) -> int:
    new_path, dataset = Path(argv[0]), argv[1]
    new = [s for s in _load(new_path) if s.row == "free_sql"]
    owners = yaml.safe_load(
        (paths.context_src_dir(dataset) / "owners.yaml").read_text(encoding="utf-8")
    )["dimensions"]
    text = report(_load(paths.repo_root() / SAVED), new, owners)
    results = paths.repo_root() / "evals" / "results"
    (results / "v2_free_sql.md").write_text(text, encoding="utf-8")
    (results / "v2_free_sql_scores.jsonl").write_text(
        "".join(s.model_dump_json() + "\n" for s in new), encoding="utf-8"
    )
    print(text)
    print(f"written to {results / 'v2_free_sql.md'}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
