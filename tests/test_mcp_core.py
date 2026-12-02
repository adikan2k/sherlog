"""The MCP server's core (D-077): it runs the agent to the approval pause and stops.
A scripted model on the toy north drop; no real API call."""

import json
from pathlib import Path

import pytest

from agent.config import load_config
from agent.llm import Budget, BudgetExceeded, FakeClient, ModelUnavailable
from mcp_server.core import Refused, Sherlog, Source
from tests import toy
from tests.test_graph import script

WEEK = str(toy.WEEK25)


@pytest.fixture
def world(broken, tmp_path):
    ctx = broken(toy.DROP_NORTH_70)
    source = Source(
        config_dir=toy.TOY_DIR,
        db=ctx.context_dir.parent / "case.duckdb",
        context=ctx.context_dir,
        dashboards=toy.TOY_DIR / "dashboards",
    )
    return {"toy": source}, tmp_path / "mcp"


def sherlog(world, make_llm=None, per_run=0.15, total=1.0):
    sources, runs = world
    return Sherlog(
        sources=sources,
        make_llm=make_llm or (lambda budget: script()),
        runs_dir=runs,
        max_usd_per_run=per_run,
        budget=Budget(total),
    )


def test_list_metrics_names_each_metric_and_the_weeks(world):
    (entry,) = sherlog(world).list_metrics()
    assert entry["dataset"] == "toy"
    assert {m["name"] for m in entry["metrics"]} == set(load_config(toy.TOY_DIR).metrics)
    assert {"sales", "late_share"} <= {m["name"] for m in entry["metrics"]}
    assert entry["first_week"] == "2024-01-01" and entry["last_week"] == "2024-07-22"
    assert all(m["dimensions"] and m["kind"] for m in entry["metrics"])


def test_an_investigation_stops_at_the_approval_pause(world):
    s = sherlog(world)
    reply = s.investigate("toy", "sales", WEEK)
    assert reply["status"] == "pending approval"
    assert reply["report_id"] == f"sales_{WEEK}_1"
    assert reply["cause_type"] == "internal_business_change"
    assert reply["owners"] and reply["report"]
    assert "python -m agent.cli investigate --dataset toy --metric sales" in reply["to_approve"]
    _, runs = world
    assert not list(runs.rglob("outbox")) and not list(runs.rglob("*.yaml"))  # nothing delivered
    saved = json.loads((runs / "toy" / f"sales_{WEEK}_1.json").read_text(encoding="utf-8"))
    assert saved["reply"] == reply and saved["investigation"]["review"] is None


def test_the_draft_is_the_pause_payloads_text(world):
    s = sherlog(world)
    reply = s.investigate("toy", "sales", WEEK)
    _, runs = world
    saved = json.loads((runs / "toy" / f"sales_{WEEK}_1.json").read_text(encoding="utf-8"))
    assert reply["report"] == saved["investigation"]["answer"]["text"]
    assert "{ev:" not in reply["report"]  # code filled in every number
    assert reply["validity"] == 1.0


def test_asking_twice_gives_two_reports(world):
    s = sherlog(world)
    first = s.investigate("toy", "sales", WEEK)["report_id"]
    second = s.investigate("toy", "sales", WEEK)["report_id"]
    assert (first, second) == (f"sales_{WEEK}_1", f"sales_{WEEK}_2")


def test_a_report_can_be_read_back(world):
    s = sherlog(world)
    reply = s.investigate("toy", "sales", WEEK)
    assert s.get_report(reply["report_id"]) == reply


@pytest.mark.parametrize(
    ("dataset", "metric", "week", "says"),
    [
        ("nowhere", "sales", WEEK, "toy"),  # lists the datasets
        ("toy", "nope", WEEK, "sales"),  # lists the metrics
        ("toy", "sales", "2024-06-26", "2024-06-24"),  # names the Monday
        ("toy", "sales", "2030-01-07", "2024-07-22"),  # the data range
        ("toy", "sales", "June 24", "YYYY-MM-DD"),
    ],
)
def test_bad_input_is_refused_before_any_model_call(world, dataset, metric, week, says):
    def no_model(budget):
        raise AssertionError("the model must not be built for a refused request")

    with pytest.raises(Refused, match=says):
        sherlog(world, make_llm=no_model).investigate(dataset, metric, week)


@pytest.mark.parametrize("report_id", ["../secret", "a\\b", f"sales_{WEEK}_1/../x", "", "x" * 200])
def test_a_report_id_that_is_not_one_is_refused(world, report_id):
    with pytest.raises(Refused, match="report id"):
        sherlog(world).get_report(report_id)


def test_a_missing_report_is_refused(world):
    with pytest.raises(Refused, match="no report"):
        sherlog(world).get_report(f"sales_{WEEK}_9")


def test_without_the_api_switch_nothing_is_spent(world):
    def off(budget):
        raise ModelUnavailable("real API calls are off; set SHERLOG_ALLOW_API=1 for an eval run")

    s = sherlog(world, make_llm=off)
    with pytest.raises(Refused, match="SHERLOG_ALLOW_API"):
        s.investigate("toy", "sales", WEEK)
    assert s.budget.spent == 0
    _, runs = world
    assert not runs.exists() or not list(runs.rglob("*.json"))


def test_money_running_out_mid_run_still_returns_a_draft_and_says_so(world):
    s = sherlog(
        world, make_llm=lambda budget: FakeClient({"hypothesize": [BudgetExceeded("spent")]})
    )
    reply = s.investigate("toy", "sales", WEEK)
    assert reply["status"] == "pending approval"
    assert reply["stop_reason"] == "budget reached"
    assert reply["report"].startswith("Sherlog:")  # code wrote it; no model draft


def test_once_the_servers_money_is_spent_it_refuses(world):
    s = sherlog(world, total=0.10)
    s.budget.charge(0.10)
    with pytest.raises(Refused, match="budget"):
        s.investigate("toy", "sales", WEEK)


def test_each_run_sits_under_the_servers_budget(world):
    seen = []

    def make(budget):
        seen.append(budget)
        return script()

    s = sherlog(world, make_llm=make, per_run=0.15)
    s.investigate("toy", "sales", WEEK)
    assert seen[0].max_usd == 0.15 and seen[0].parent is s.budget


# --- the final review's fixes (D-077) -----------------------------------------------------


class Charging:
    """The scripted model, charging its budget before each reply as the real client does."""

    def __init__(self, inner, budget, usd):
        self.inner, self.budget, self.usd = inner, budget, usd

    def __getattr__(self, name):
        return getattr(self.inner, name)

    def complete(self, schema, system, user, *, step):
        if self.budget.would_exceed(self.usd):
            self.budget.exhausted = True
            raise BudgetExceeded("no money")
        self.budget.charge(self.usd)
        return self.inner.complete(schema, system, user, step=step)


def test_the_servers_cap_refuses_once_a_call_was_turned_away(world):  # review issue 2
    s = sherlog(world, make_llm=lambda budget: Charging(script(), budget, 0.06), total=0.10)
    with pytest.raises(Refused, match="budget"):
        s.investigate("toy", "sales", WEEK)  # the second model call would pass $0.10
    assert s.budget.spent < s.budget.max_usd  # spending stops short of the cap
    with pytest.raises(Refused, match="budget"):
        s.investigate("toy", "sales", WEEK)  # and the server keeps refusing
    _, runs = world
    assert not list(runs.rglob("sales_*.json"))  # no half report was kept


def test_a_failed_investigation_is_refused_plainly_and_leaves_nothing(world, tmp_path):  # issue 3
    sources, runs = world
    bad = tmp_path / "bad.duckdb"
    bad.write_bytes(b"not a database")
    broken_source = {"toy": sources["toy"].__class__(**{**sources["toy"].__dict__, "db": bad})}
    s = sherlog((broken_source, runs))
    with pytest.raises(Refused, match="could not"):
        s.investigate("toy", "sales", WEEK)
    assert not list(runs.rglob("*.json"))


def test_the_note_claims_re_runs_only_when_numbers_were_cited(world):  # issue 9
    cited = sherlog(world).investigate("toy", "sales", WEEK)
    assert cited["validity"] == 1.0 and "re-ran" in cited["note"]
    none = sherlog(
        world, make_llm=lambda b: FakeClient({"hypothesize": [BudgetExceeded("spent")]})
    ).investigate("toy", "sales", WEEK)
    assert "budget reached" in none["note"]  # the draft says so itself, not only stop_reason
    from mcp_server.core import _note

    uncited = _note(None, None)
    assert "re-ran" not in uncited and "no cited evidence" in uncited


def test_no_dataset_found_says_where_it_looked():  # review issue 1
    s = Sherlog(
        sources={},
        make_llm=lambda budget: script(),
        runs_dir=Path("unused"),
        max_usd_per_run=0.15,
        budget=Budget(1.0),
    )
    for call in (s.list_metrics, lambda: s.investigate("olist", "orders", "2018-05-21")):
        with pytest.raises(Refused, match="SHERLOG_DATA_DIR"):
            call()
