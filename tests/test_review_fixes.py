"""Findings of the week-2 final review, each pinned by a test written before its fix."""

import pytest

from agent.guard import SqlRejected, allowed_tables, guard_sql
from agent.record import Alert, Investigation
from agent.tools import call_tool
from tests import toy


def fresh():
    return Investigation(dataset="toy", alert=Alert(metric="sales", week_start=toy.WEEK25))


# --- C1: a DuckDB error inside a tool is a refusal, not a crash -------------------------


def test_c1_bad_column_in_run_sql_is_refused(toy_ctx):
    _, call, summary = call_tool(
        fresh(), toy_ctx, "run_sql", {"select": "SELECT nosuchcol FROM sales"}, 1
    )
    assert summary is None and "nosuchcol" in call.error


def test_c1_unknown_dimension_in_timing_is_refused(toy_ctx):
    _, call, summary = call_tool(
        fresh(), toy_ctx, "timing", {"dimension": "nosuchdim", "segment": "x"}, 1
    )
    assert summary is None and "nosuchdim" in call.error


# --- C2: timing cannot carry model text into SQL ----------------------------------------


def test_c2_timing_dimension_must_be_a_known_dimension(toy_ctx, tmp_path):
    secret = tmp_path / "secret.csv"
    secret.write_text("a\n41\n", "utf-8")
    hostile = f"(SELECT max(a) FROM read_csv('{secret.as_posix()}'))"
    inv, call, summary = call_tool(
        fresh(), toy_ctx, "timing", {"dimension": hostile, "segment": "1"}, 1
    )
    assert summary is None and "dimension" in call.error and inv.evidence == {}


# --- C3 and I1: the guard's holes --------------------------------------------------------

ALLOWED = {"sales", "sale_facts"}


@pytest.mark.parametrize(
    "sql",
    [
        "SELECT * FROM sales, LATERAL read_csv('C:/secret.csv')",  # C3
        (
            "SELECT (SELECT count(*) FROM _meta) FROM sales "
            "WHERE EXISTS (WITH _meta AS (SELECT 1 AS x) SELECT x FROM _meta)"
        ),  # I1: nested CTE
        "WITH tables AS (SELECT 1) SELECT table_name FROM information_schema.tables",  # I1
        "SELECT * FROM main.secret_table",  # I1: schema-qualified
        "WITH a AS (SELECT * FROM b), b AS (SELECT 1 AS x) SELECT * FROM a",  # used before defined
        "SELECT * FROM sales LIMIT 50%",  # I1: percent limit
        "SELECT * FROM sales LIMIT 1e9",  # I1: non-integer limit
        "SELECT 42 AS made_up",  # I2: no table at all
    ],
)
def test_guard_rejects(sql):
    with pytest.raises(SqlRejected):
        guard_sql(sql, ALLOWED)


def test_guard_still_allows_a_top_level_cte():
    out = guard_sql("WITH n AS (SELECT region FROM sales) SELECT count(*) FROM n", ALLOWED)
    assert "LIMIT 1000" in out


def test_guard_allowed_tables_unchanged(toy_ctx):
    assert "sales" in allowed_tables(toy_ctx.config)


# --- group 2: report honesty and failure handling ---------------------------------------

import httpx
import openai

from agent.adjudicate import adjudicate
from agent.agent_classify import ClassProposal, abstain_routing, check_proposal
from agent.draft import fallback, fill
from agent.graph import check_review
from agent.hypothesize import HypothesisSet
from agent.llm import Budget, FakeClient, ModelUnavailable, OpenAIClient
from agent.record import Adjudication, Classification, Evidence
from agent.report import render_report
from agent.runner import run_b1
from agent.test_loop import test_loop
from evals.b0 import B0Reply
from tests.test_adjudicate_draft import hyp


@pytest.fixture
def dropped(broken):
    ctx = broken(toy.DROP_NORTH_70)
    return ctx, run_b1(Alert(metric="sales", week_start=toy.WEEK25), ctx)


def test_i2_abstain_reason_carries_no_model_text(dropped):
    ctx, inv = dropped
    h = hyp("h1").model_copy(update={"claim": "SP orders fell 40% after the strike"})
    routing = abstain_routing(inv.model_copy(update={"hypotheses": [h]}), ctx)
    assert "40%" not in routing.reason and "strike" not in routing.reason and "h1" in routing.reason


def test_i2_fill_refuses_text_from_evidence(dropped):
    _, inv = dropped
    ev = Evidence(label="log", queries=[], result={"entries": [{"summary": "revenue fell 73%"}]})
    inv = inv.model_copy(update={"evidence": {"ev-1": ev}})
    with pytest.raises(KeyError):
        fill("{ev:ev-1.entries.0.summary}", inv, "relative")


def test_i2_fill_uses_only_evidence_that_re_ran(dropped):
    _, inv = dropped
    ev = Evidence(label="x", queries=[], result={"value": 42})
    adj = Adjudication(
        rerun={"ev-1": True},
        validity=1.0,
        uncovered=[],
        confidence="high",
        abstain=False,
        reasons=[],
    )
    inv = inv.model_copy(update={"evidence": {"ev-1": ev, "ev-2": ev}, "adjudication": adj})
    assert fill("{ev:ev-1.value}", inv, "relative") == "42"
    with pytest.raises(KeyError):
        fill("{ev:ev-2.value}", inv, "relative")


def test_i3_report_and_fallback_say_why_the_run_stopped(dropped):
    ctx, inv = dropped
    adj = Adjudication(
        rerun={},
        validity=1.0,
        uncovered=[],
        confidence="low",
        abstain=True,
        reasons=["0 hypotheses survived; exactly one is needed"],
    )
    c = Classification(cause_type=None, object=None, rule="abstain")
    inv = inv.model_copy(
        update={"stop_reason": "budget reached", "adjudication": adj, "classification": c}
    )
    report = render_report(inv)
    assert "budget reached" in report and "too little history" not in report
    assert "I don't know" in report and "B1: statistics only" not in report
    assert "budget reached" in fallback(inv, ctx) and "I don't know" in fallback(inv, ctx)


def test_i3_report_names_a_dashboard_object(dropped):
    _, inv = dropped
    c = Classification(cause_type="dashboard_logic_bug", object="sales_weekly", rule="x")
    assert "affected dashboard: sales_weekly" in render_report(
        inv.model_copy(update={"classification": c})
    )


def api_error():
    return openai.APIError(
        "server error", httpx.Request("POST", "https://example.invalid"), body=None
    )


class Boom:
    def __init__(self, error):
        self.responses = self
        self.error = error

    def parse(self, **kwargs):
        raise self.error


@pytest.mark.parametrize("error", [api_error(), ValueError("bad schema")])
def test_i4_other_api_failures_become_model_unavailable(tmp_path, error):
    client = OpenAIClient(
        "m",
        {"input": 0.1, "cached_input": 0.01, "output": 0.5},
        tmp_path,
        0,
        Budget(1.0),
        sdk=Boom(error),
        retry_on=(TimeoutError,),
        wait_max=0,
    )
    with pytest.raises(ModelUnavailable):
        client.complete(HypothesisSet, "s", "u", step="x")


def test_i4_extra_hypotheses_and_pairs_are_dropped_not_fatal():
    from agent.record import Pair, ProposedHypothesis

    p = ProposedHypothesis(
        id="",
        cause_type="no_real_change",
        object=None,
        pairs=[],
        cause_id="none",
        claim="c",
        test_plan=[],
    )
    assert len(HypothesisSet(hypotheses=[p] * 7).hypotheses) == 5
    pairs = [Pair(dimension="d", segment=str(i)) for i in range(4)]
    assert (
        len(B0Reply(cause_type=None, object=None, pairs=pairs, cause_id="none", text="").pairs) == 3
    )


def test_i5_no_change_refused_on_a_dashboard_mismatch(dropped):
    ctx, inv = dropped
    reconcile = inv.reconcile.model_copy(update={"mismatch": True})
    scan = inv.scan.model_copy(
        update={"findings": [f.model_copy(update={"flagged": False}) for f in inv.scan.findings]}
    )
    b1 = Classification(
        cause_type="dashboard_logic_bug", object="sales_weekly", rule="dashboard_mismatch"
    )
    inv = inv.model_copy(update={"reconcile": reconcile, "scan": scan, "classification": b1})
    c = check_proposal(
        ClassProposal(cause_type="no_real_change", object=None, cause_id="none"), inv, ctx
    )
    assert c.cause_type == "dashboard_logic_bug" and c.rule.startswith("model+override:")


def test_i5_no_change_refused_when_the_total_moved(dropped):
    ctx, inv = dropped
    scan = inv.scan.model_copy(
        update={"findings": [f.model_copy(update={"flagged": False}) for f in inv.scan.findings]}
    )
    inv = inv.model_copy(update={"scan": scan})
    assert inv.baseline.status == "moved"
    c = check_proposal(
        ClassProposal(cause_type="no_real_change", object=None, cause_id="none"), inv, ctx
    )
    assert c.cause_type == "internal_business_change"


def test_i6_interval_and_time_results_re_run_after_a_save(dropped):
    import json as _json

    from agent.record import Investigation as Inv
    from tests.test_adjudicate_draft import step

    ctx, inv = dropped
    sql = "SELECT INTERVAL 3 DAY AS d, TIME '10:00:00' AS t, count(*) AS n FROM sales"
    script = [
        step("call_tool", "run_sql", {"select": sql}),
        step("label", hypothesis_id="h1", label="supported", cites=["ev-1"]),
        step("finish"),
    ]
    inv = test_loop(
        inv.model_copy(update={"hypotheses": [hyp("h1")]}), ctx, FakeClient({"test_loop": script})
    )
    assert inv.tool_calls[0].error is None
    saved = Inv.model_validate(_json.loads(inv.model_dump_json()))
    assert adjudicate(saved, ctx).adjudication.rerun == {"ev-1": True}


def test_i11_bad_edit_lists_the_valid_choices(toy_ctx):
    _, error = check_review(
        {
            "action": "edit",
            "cause_type": "pipeline_data_bug",
            "object": "sales",
            "owners": ["mars"],
            "cause_id": "aliens",
            "reason": "r",
        },
        toy_ctx,
    )
    assert "shop-data" in error and "missing_load" in error


def test_i11_no_change_edit_needs_no_owner(toy_ctx):
    review, error = check_review(
        {
            "action": "edit",
            "cause_type": "no_real_change",
            "object": None,
            "owners": [],
            "cause_id": "none",
            "reason": "quiet",
        },
        toy_ctx,
    )
    assert error is None and review.owners == []


def test_i11_edit_object_must_exist(toy_ctx):
    _, error = check_review(
        {
            "action": "edit",
            "cause_type": "pipeline_data_bug",
            "object": "nosuch",
            "owners": ["shop-data"],
            "cause_id": "missing_load",
            "reason": "r",
        },
        toy_ctx,
    )
    assert "nosuch" in error


def test_i5_a_supported_no_change_needs_quiet_facts(dropped):
    from agent.verdicts import apply_rules

    ctx, inv = dropped
    h = hyp("h1", (), "no_real_change").model_copy(update={"label": "supported"})
    checked = apply_rules(h, inv, ctx)
    assert checked.label == "unclear" and "moved" in checked.rule_note


# --- group 3: scoring and the eval -----------------------------------------------------

from contextlib import nullcontext

from agent.record import Pair
from evals.b0 import run_b0
from evals.recipes import Case, Labels
from evals.runner import Job, _validity, evaluate
from evals.score import score_case
from evals.validity import typed_validity

NORTH = Pair(dimension="region", segment="north")


def b0_answer(ctx, **reply):
    base = {
        "cause_type": "internal_business_change",
        "object": None,
        "pairs": [NORTH],
        "cause_id": "unknown",
        "text": "t",
    }
    return run_b0(
        Alert(metric="sales", week_start=toy.WEEK25),
        ctx,
        FakeClient({"b0": [B0Reply(**{**base, **reply})]}),
    ).answer


def test_i7_b0_can_state_a_mechanism(dropped):
    ctx, _ = dropped
    assert b0_answer(ctx, mechanism="mix").mechanism == "mix"


def test_i7_b0_routes_a_data_bug_to_the_table_owner(dropped):
    ctx, _ = dropped
    a = b0_answer(ctx, cause_type="pipeline_data_bug", object="sales")
    assert a.owners == ["shop-data"]


def case_with(labels):
    return Case(
        id="c1",
        dataset="toy",
        split="dev",
        template="t",
        seed="s",
        alert=Alert(metric="sales", week_start=toy.WEEK25),
        params={},
        labels=labels,
    )


def test_i7_listed_pairs_do_not_spoil_a_no_change_answer(dropped):
    ctx, _ = dropped
    inv = run_b0(
        Alert(metric="sales", week_start=toy.WEEK25),
        ctx,
        FakeClient(
            {
                "b0": [
                    B0Reply(
                        cause_type="no_real_change",
                        object=None,
                        pairs=[NORTH],
                        cause_id="none",
                        text="t",
                    )
                ]
            }
        ),
    )
    s = score_case(case_with(Labels(cause_type="no_real_change", owner=[], why="none")), inv)
    assert s.where_top1 and s.cause_type_ok


def test_i8_typed_validity_reads_points_signs_and_dates():
    assert typed_validity("rose 2.3 points", [0.023]) == 1.0
    assert typed_validity("the 4-week median, week of May 21, 2018", [1.0]) is None
    assert typed_validity("moved +12.5%", [-0.125]) == 0.0  # a stated sign must agree
    assert typed_validity("fell 12.5%", [-0.125]) == 1.0


def test_i8_agent_validity_is_none_when_nothing_was_cited(dropped):
    _, inv = dropped
    adj = Adjudication(
        rerun={}, validity=1.0, uncovered=[], confidence="low", abstain=True, reasons=[]
    )
    assert _validity("agent", inv.model_copy(update={"adjudication": adj})) is None


def test_i8_ablation_sources_include_what_the_model_was_shown(dropped):
    from agent.answer import answer_stage

    ctx, inv = dropped
    share = inv.attribution.ranked[1].explained_share  # channel = web, shown in the summary
    inv = answer_stage(inv, ctx)
    inv = inv.model_copy(
        update={"answer": inv.answer.model_copy(update={"text": f"web explains {share:.0%}"})}
    )
    assert _validity("ablation", inv) == 1.0


def test_i9_a_cache_hit_keeps_its_cost_and_is_marked(tmp_path):
    from tests.test_llm import Reply, client, fake_sdk, response

    sdk, _ = fake_sdk([response(Reply(answer="yes"))])
    first = client(tmp_path, sdk)
    first.complete(Reply, "s", "u", step="x")
    again = client(tmp_path, sdk)
    again.complete(Reply, "s", "u", step="x")
    assert again.usage[0].cached and again.usage[0].usd == first.usage[0].usd > 0
    assert again.budget.spent == 0.0  # nothing was spent the second time


def test_i10_two_supported_business_causes_are_one_cause(dropped):
    ctx, inv = dropped
    web = Pair(dimension="channel", segment="web")
    hs = [
        hyp("h1").model_copy(update={"label": "supported"}),
        hyp("h2", (web,)).model_copy(update={"label": "supported"}),
        hyp("h3", (Pair(dimension="channel", segment="app"),)),
    ]
    a = adjudicate(inv.model_copy(update={"hypotheses": hs}), ctx).adjudication
    assert not a.abstain and a.confidence == "high"


class Exploding(FakeClient):
    def complete(self, *args, **kwargs):
        raise RuntimeError("something unforeseen")


def test_i4_one_failing_run_does_not_stop_the_eval(dropped, tmp_path):
    ctx, _ = dropped
    case = case_with(
        Labels(
            cause_type="internal_business_change",
            owner=["regional-sales"],
            where=[NORTH],
            why="unknown",
        )
    )
    result = evaluate(
        [Job(case=case, open=lambda: nullcontext(ctx))],
        ["b1plus", "agent"],
        runs=2,
        make_llm=lambda row, r, b: Exploding({}),
        budget=Budget(1.0),
        runs_dir=tmp_path,
    )
    agent = [s for s in result.scores if s.row == "agent"]
    assert len(agent) == 2 and all(s.abstained and "unforeseen" in s.error for s in agent)
    lines = (tmp_path / "scores.jsonl").read_text("utf-8").splitlines()
    assert len(lines) == 3  # written as the eval goes, so a crash keeps what was done
