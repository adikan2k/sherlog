"""The daily smoke set (D-080): ten daily toy cases through the full agent, replayed from
recorded replies and judged by the same gate as the weekly one. No API call is made.

Recorded once, 2026-12-02, with the owner's approval and a hard cap of $0.50 for the set:
    SHERLOG_RECORD_SMOKE=1 SHERLOG_ALLOW_API=1 uv run pytest tests/test_smoke_daily.py
"""

import json
import os

import pytest

from agent.graph import investigate
from agent.llm import Budget, OpenAIClient, ReplayClient, load_prices
from agent.paths import repo_root
from agent.record import Pair
from evals.daily_toy import daily_cases, open_case
from evals.gate import gate
from evals.recipes import Case, Labels
from evals.score import score_case
from tests.toy import DAY_DIR

SMOKE_DIR = repo_root() / "evals" / "smoke_daily"
REPLIES = SMOKE_DIR / "replies"
BASELINE = SMOKE_DIR / "baseline.json"
MODEL = "gpt-6-luna"
RECORD = os.environ.get("SHERLOG_RECORD_SMOKE") == "1"
TOTAL = Budget(0.50)  # the owner's cap, for the whole set (2026-12-02)
PER_CASE = 0.10


def case_budget() -> Budget:
    return Budget(PER_CASE, parent=TOTAL)


def client():
    if RECORD:
        return OpenAIClient(MODEL, load_prices()[MODEL], REPLIES, 0, case_budget())
    return ReplayClient(MODEL, REPLIES, run_index=0)


def run_smoke(toy_db, toy_daily_config, tmp_path):
    scores, validity, usd = [], [], []
    for case in daily_cases():
        expect = case.expect
        where = [Pair(dimension=expect.dimension, segment=expect.segment)] if expect.segment else []
        labelled = Case(
            id=f"daily-{case.name}",
            dataset="toy_daily",
            split="dev",
            template="daily_toy",
            seed="smoke",
            alert=case.alert,
            params={},
            labels=Labels(
                cause_type=expect.cause_type,
                owner=expect.owner,
                where=where,
                why=expect.why,
            ),
        )
        llm = client()
        with open_case(case, toy_db, toy_daily_config, DAY_DIR, tmp_path / case.name) as ctx:
            inv = investigate(
                case.alert, ctx, llm, runs_dir=tmp_path / "runs", run_id=f"daily-{case.name}"
            )
        scores.append(score_case(labelled, inv))
        if inv.adjudication is not None and inv.adjudication.rerun:
            validity.append(inv.adjudication.validity)
        usd.append(sum(u.usd for u in llm.usage))
    return {
        "cause_type_ok": sum(s.cause_type_ok for s in scores),
        "false_cause": sum(s.false_cause for s in scores),
        "mean_usd": sum(usd) / len(usd),
        "validity": min(validity) if validity else 1.0,
    }


def test_the_daily_smoke_cap_is_fifty_cents():
    assert TOTAL.max_usd == 0.50
    budget = case_budget()
    assert budget.max_usd == 0.10 and budget.parent is TOTAL
    dear = Budget(0.10, parent=Budget(0.05))
    assert dear.would_exceed(0.06)  # a case may not spend what the set has left


@pytest.mark.skipif(
    not RECORD and not BASELINE.is_file() and not os.environ.get("CI"),
    reason="daily smoke replies not recorded yet (D-080)",
)
def test_the_gate_passes_on_the_recorded_daily_set(toy_db, toy_daily_config, tmp_path):
    totals = run_smoke(toy_db, toy_daily_config, tmp_path)
    if RECORD:
        BASELINE.write_text(json.dumps(totals, indent=2) + "\n", encoding="utf-8")
    result = gate(totals, json.loads(BASELINE.read_text(encoding="utf-8")))
    assert result.passed, "; ".join(result.reasons)
