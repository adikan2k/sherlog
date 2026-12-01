"""The CI gate's rules and the replay client (D-067)."""

import pytest

from agent.llm import ReplayClient, ReplayMiss
from agent.record import Alert
from evals.gate import GateResult, gate

BASE = {"cause_type_ok": 8, "false_cause": 1, "mean_usd": 0.002, "validity": 1.0}


def run(**over):
    return {**BASE, **over}


def test_the_same_scores_pass():
    assert gate(run(), BASE) == GateResult(passed=True, reasons=[])


@pytest.mark.parametrize(
    ("over", "words"),
    [
        ({"validity": 0.95}, "validity"),
        ({"false_cause": 3}, "false causes"),
        ({"cause_type_ok": 5}, "cause type"),
        ({"mean_usd": 0.0027}, "cost"),
    ],
)
def test_each_rule_fails_the_gate(over, words):
    result = gate(run(**over), BASE)
    assert not result.passed and any(words in r for r in result.reasons)


def test_small_moves_pass():
    assert gate(run(false_cause=2, cause_type_ok=6, mean_usd=0.0026), BASE).passed


def test_replay_miss_fails_and_never_calls_the_api(tmp_path, monkeypatch):
    monkeypatch.setenv("SHERLOG_ALLOW_API", "1")  # even allowed, replay never calls out
    client = ReplayClient("gpt-6-luna", tmp_path, run_index=0)
    with pytest.raises(ReplayMiss, match="SHERLOG_RECORD_SMOKE"):
        client.complete(Alert, "system", "user", step="test")


def test_replay_returns_what_was_recorded(tmp_path):
    from agent.llm import cache_key

    key = cache_key("gpt-6-luna", Alert, "s", "u", 0)
    (tmp_path / f"{key}.json").write_text(
        '{"output": {"metric": "sales", "week_start": "2024-06-24"}, "usage": '
        '{"input_tokens": 1, "cached_tokens": 0, "output_tokens": 1, "usd": 0.001}}'
    )
    client = ReplayClient("gpt-6-luna", tmp_path, run_index=0)
    assert client.complete(Alert, "s", "u", step="x").metric == "sales"
    assert client.usage[0].usd == 0.001 and client.usage[0].cached
