"""The LLM client: cost, cache, budget, retries, refusals, the fake client, the tracer.
No test here touches the network."""

import json
from types import SimpleNamespace

import pytest
from pydantic import BaseModel

from agent.llm import (
    Budget,
    BudgetExceeded,
    FakeClient,
    ModelUnavailable,
    OpenAIClient,
    cost,
    load_prices,
)
from agent.trace import Tracer

PRICES = {"input": 0.10, "cached_input": 0.01, "output": 0.50}


class Reply(BaseModel):
    answer: str


def fake_sdk(results):
    """An object shaped like openai.OpenAI() whose responses.parse returns or raises in turn."""
    calls = []

    def parse(**kwargs):
        calls.append(kwargs)
        result = results.pop(0)
        if isinstance(result, Exception):
            raise result
        return result

    return SimpleNamespace(responses=SimpleNamespace(parse=parse)), calls


def response(parsed, input_tokens=1000, cached=200, output=100):
    usage = SimpleNamespace(
        input_tokens=input_tokens,
        input_tokens_details=SimpleNamespace(cached_tokens=cached),
        output_tokens=output,
    )
    return SimpleNamespace(output_parsed=parsed, usage=usage)


def client(tmp_path, sdk, budget=None, run_index=0, **kw):
    return OpenAIClient(
        "gpt-6-luna",
        PRICES,
        tmp_path / "cache",
        run_index,
        budget or Budget(1.0),
        sdk=sdk,
        wait_max=0.01,
        **kw,
    )


def test_prices_come_from_the_file():
    prices = load_prices()["gpt-6-luna"]
    assert (prices["input"], prices["cached_input"], prices["output"]) == (0.10, 0.01, 0.50)


def test_parse_and_cost(tmp_path):
    sdk, calls = fake_sdk([response(Reply(answer="yes"))])
    c = client(tmp_path, sdk)
    assert c.complete(Reply, "system", "user", step="s").answer == "yes"
    # 800 fresh input tokens, 200 cached, 100 output
    assert cost(PRICES, 1000, 200, 100) == pytest.approx(0.000080 + 0.000002 + 0.000050)
    assert c.usage[0].usd == pytest.approx(0.000132)
    assert calls[0]["model"] == "gpt-6-luna" and calls[0]["text_format"] is Reply
    assert [m["role"] for m in calls[0]["input"]] == ["system", "user"]


def test_cache_hit_makes_no_call(tmp_path):
    sdk, calls = fake_sdk([response(Reply(answer="yes"))])
    first = client(tmp_path, sdk)
    first.complete(Reply, "s", "u", step="x")
    again = client(tmp_path, sdk)  # a fresh client, same cache folder
    assert again.complete(Reply, "s", "u", step="x").answer == "yes"
    assert len(calls) == 1 and again.usage[0].cached  # its cost is kept, not charged


def test_run_index_separates_cache_entries(tmp_path):
    sdk, calls = fake_sdk([response(Reply(answer="a")), response(Reply(answer="b"))])
    assert client(tmp_path, sdk, run_index=0).complete(Reply, "s", "u", step="x").answer == "a"
    assert client(tmp_path, sdk, run_index=1).complete(Reply, "s", "u", step="x").answer == "b"
    assert len(calls) == 2


def test_a_run_budget_charges_and_respects_the_total():
    total = Budget(1.0)
    run = Budget(0.5, parent=total)
    run.charge(0.4)
    assert total.spent == pytest.approx(0.4)
    assert run.would_exceed(0.2) and not total.exhausted  # the run's own cap
    other = Budget(0.5, parent=total)
    other.charge(0.5)
    assert other.would_exceed(0.2) and total.exhausted  # the total is spent: the eval stops


def test_budget_refuses_a_call(tmp_path):
    sdk, calls = fake_sdk([response(Reply(answer="yes"))])
    budget = Budget(0.0000001)
    assert budget.exhausted is False
    with pytest.raises(BudgetExceeded):
        client(tmp_path, sdk, budget=budget).complete(Reply, "s", "u", step="x")
    assert calls == [] and budget.exhausted  # the eval runner stops on this flag


def test_spending_is_charged_to_the_budget(tmp_path):
    sdk, _ = fake_sdk([response(Reply(answer="yes"))])
    budget = Budget(1.0)
    client(tmp_path, sdk, budget=budget).complete(Reply, "s", "u", step="x")
    assert budget.spent == pytest.approx(0.000132)


def test_retries_then_model_unavailable(tmp_path):
    sdk, calls = fake_sdk([ConnectionError("down")] * 3)
    c = client(tmp_path, sdk, retry_on=(ConnectionError,), max_attempts=3)
    with pytest.raises(ModelUnavailable):
        c.complete(Reply, "s", "u", step="x")
    assert len(calls) == 3


def test_a_retry_that_succeeds(tmp_path):
    sdk, calls = fake_sdk([ConnectionError("blip"), response(Reply(answer="ok"))])
    c = client(tmp_path, sdk, retry_on=(ConnectionError,), max_attempts=3)
    assert c.complete(Reply, "s", "u", step="x").answer == "ok" and len(calls) == 2


def test_refusal_is_model_unavailable(tmp_path):
    sdk, _ = fake_sdk([response(None)])
    with pytest.raises(ModelUnavailable):
        client(tmp_path, sdk).complete(Reply, "s", "u", step="x")


def test_fake_client_script():
    fake = FakeClient({"hypothesize": [Reply(answer="one"), ModelUnavailable("gone")]})
    assert fake.complete(Reply, "sys", "usr", step="hypothesize").answer == "one"
    with pytest.raises(ModelUnavailable):
        fake.complete(Reply, "sys", "usr", step="hypothesize")
    assert fake.calls[0] == {"step": "hypothesize", "system": "sys", "user": "usr"}


def test_tracer_writes_jsonl(tmp_path):
    tracer = Tracer(tmp_path / "trace.jsonl")
    tracer.record("baseline", 12.5, None, {"status": "moved"})
    line = json.loads((tmp_path / "trace.jsonl").read_text().splitlines()[0])
    assert (
        line["node"] == "baseline" and line["ms"] == 12.5 and line["summary"] == {"status": "moved"}
    )


def test_no_network_in_tests(tmp_path, monkeypatch):
    monkeypatch.delenv("SHERLOG_ALLOW_API", raising=False)
    with pytest.raises(ModelUnavailable, match="SHERLOG_ALLOW_API"):
        OpenAIClient("gpt-6-luna", PRICES, tmp_path, 0, Budget(1.0))
