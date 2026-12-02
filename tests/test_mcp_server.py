"""The MCP server through the protocol itself (D-077): the SDK's in-memory client lists
the tools and calls them, so arguments are validated and results built exactly as a
host like Claude would see them. A scripted model; no real API call."""

import pytest
from mcp import Client

from agent.llm import Budget
from mcp_server.core import Sherlog
from mcp_server.server import build_server, real_client_factory
from tests import toy
from tests.test_graph import script
from tests.test_mcp_core import world  # noqa: F401 -- the toy north drop, as a fixture

WEEK = str(toy.WEEK25)


@pytest.fixture
def anyio_backend():
    return "asyncio"


def server_for(world, make_llm=None, total=1.0):  # noqa: F811
    sources, runs = world
    sherlog = Sherlog(
        sources=sources,
        make_llm=make_llm or (lambda budget: script()),
        runs_dir=runs,
        max_usd_per_run=0.15,
        budget=Budget(total),
    )
    return build_server(sherlog), sherlog


@pytest.mark.anyio
async def test_the_three_tools_are_listed(world):  # noqa: F811
    server, _ = server_for(world)
    async with Client(server) as client:
        tools = {t.name: t for t in (await client.list_tools()).tools}
    assert set(tools) == {"list_metrics", "investigate_alert", "get_report"}
    assert set(tools["investigate_alert"].input_schema["required"]) == {"dataset", "metric", "week"}
    assert "pending approval" in tools["investigate_alert"].description


@pytest.mark.anyio
async def test_a_case_runs_through_the_server(world):  # noqa: F811  -- the smoke test
    server, _ = server_for(world)
    async with Client(server) as client:
        listed = await client.call_tool("list_metrics", {})
        reply = await client.call_tool(
            "investigate_alert", {"dataset": "toy", "metric": "sales", "week": WEEK}
        )
        again = await client.call_tool(
            "get_report", {"report_id": reply.structured_content["report_id"]}
        )
    assert not listed.is_error and listed.structured_content["result"][0]["dataset"] == "toy"
    assert not reply.is_error
    draft = reply.structured_content
    assert draft["status"] == "pending approval" and draft["report"]
    assert draft["cause_type"] == "internal_business_change" and draft["owners"]
    assert again.structured_content == draft
    _, runs = world
    assert not list(runs.rglob("outbox"))  # nothing was delivered


@pytest.mark.anyio
async def test_a_refusal_comes_back_as_a_tool_error_the_model_can_read(world):  # noqa: F811
    server, _ = server_for(world)
    async with Client(server) as client:
        result = await client.call_tool(
            "investigate_alert", {"dataset": "toy", "metric": "sales", "week": "2024-06-26"}
        )
    assert result.is_error and result.structured_content is None
    assert "2024-06-24" in result.content[0].text  # names the Monday


@pytest.mark.anyio
async def test_without_the_api_switch_the_real_client_refuses(world, monkeypatch):  # noqa: F811
    monkeypatch.delenv("SHERLOG_ALLOW_API", raising=False)
    server, sherlog = server_for(world, make_llm=real_client_factory())
    async with Client(server) as client:
        result = await client.call_tool(
            "investigate_alert", {"dataset": "toy", "metric": "sales", "week": WEEK}
        )
    assert result.is_error and "SHERLOG_ALLOW_API" in result.content[0].text
    assert sherlog.budget.spent == 0


@pytest.mark.anyio
async def test_the_servers_budget_refuses_once_spent(world):  # noqa: F811
    server, sherlog = server_for(world, total=0.05)
    sherlog.budget.charge(0.05)
    async with Client(server) as client:
        result = await client.call_tool(
            "investigate_alert", {"dataset": "toy", "metric": "sales", "week": WEEK}
        )
    assert result.is_error and "budget" in result.content[0].text
