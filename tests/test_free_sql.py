"""The free-SQL row (D-088): a model with guarded SQL and Sherlog's reading material, and no
other structure. The model is always the fake client here."""

import json

from agent.llm import FakeClient
from agent.record import Alert, Pair
from evals.b0 import B0Reply, _owners
from evals.free_sql import FreeSqlLimits, FreeSqlStep, facts, run_free_sql
from tests import toy

ALERT = Alert(metric="sales", week_start=toy.WEEK25)
QUERY = (
    "SELECT region, COUNT(*) AS n FROM sale_facts WHERE sold_on >= DATE '2024-06-24' "
    "GROUP BY region ORDER BY region LIMIT 10"
)


def _sql(select: str = QUERY) -> FreeSqlStep:
    return FreeSqlStep(action="run_sql", select=select, query=None, answer=None)


def _search(query: str = "north") -> FreeSqlStep:
    return FreeSqlStep(action="search_docs", select=None, query=query, answer=None)


def _reply(cause_id: str = "unknown", pairs=None) -> B0Reply:
    return B0Reply(
        cause_type="internal_business_change",
        object=None,
        pairs=pairs if pairs is not None else [Pair(dimension="region", segment="north")],
        cause_id=cause_id,
        text="North fell 71%.",
    )


def _answer(reply: B0Reply | None = None) -> FreeSqlStep:
    return FreeSqlStep(action="answer", select=None, query=None, answer=reply or _reply())


def test_facts_hold_the_formula_layout_and_move_but_no_verdicts(broken):
    ctx = broken(toy.DROP_NORTH_70)
    from agent.changes import changes_stage
    from agent.record import Investigation

    inv = changes_stage(Investigation(dataset=ctx.config.dataset, alert=ALERT), ctx)
    text, numbers = facts(ctx, ALERT, inv)
    for needed in ("sale_facts(", "COUNT(*)", "sold_on", "region", "channel", "2024-06-24"):
        assert needed in text, needed
    for absent in ("Baseline:", "normal band", "spreads", "explains"):
        assert absent not in text, absent
    assert numbers and all(isinstance(n, float) for n in numbers)


def test_a_query_runs_through_the_guard_and_its_rows_are_shown(broken):
    ctx = broken(toy.DROP_NORTH_70)
    fake = FakeClient({"free_sql": [_sql(), _answer()]})
    inv = run_free_sql(ALERT, ctx, fake)
    assert [c["step"] for c in fake.calls] == ["free_sql", "free_sql"]
    assert "north" in fake.calls[1]["user"] and "row_count" in fake.calls[1]["user"]
    served = [c for c in inv.tool_calls if c.tool == "run_sql" and c.evidence_id]
    assert len(served) == 1
    assert inv.evidence[served[0].evidence_id].queries  # the guarded query is kept


def test_a_refused_query_goes_back_as_its_reason(broken):
    ctx = broken(toy.DROP_NORTH_70)
    fake = FakeClient({"free_sql": [_sql("DELETE FROM sales"), _answer()]})
    inv = run_free_sql(ALERT, ctx, fake)
    assert inv.answer is not None and inv.answer.cause_type == "internal_business_change"
    refused = [c for c in inv.tool_calls if c.error]
    assert len(refused) == 1 and refused[0].error in fake.calls[1]["user"]


def test_a_repeated_query_is_refused_without_running(broken):
    ctx = broken(toy.DROP_NORTH_70)
    fake = FakeClient({"free_sql": [_sql(), _sql(), _answer()]})
    inv = run_free_sql(ALERT, ctx, fake)
    calls = [c for c in inv.tool_calls if c.tool == "run_sql"]
    assert calls[0].evidence_id and calls[1].evidence_id is None
    assert "repeat" in calls[1].error


def test_at_the_step_limit_one_forced_answer_is_used(broken):
    ctx = broken(toy.DROP_NORTH_70)
    loop = [_sql(QUERY.replace("LIMIT 10", f"LIMIT {i + 1}")) for i in range(12)]
    final = _reply(cause_id="unknown")
    fake = FakeClient({"free_sql": loop, "free_sql_final": [final]})
    inv = run_free_sql(ALERT, ctx, fake)
    assert [c["step"] for c in fake.calls][-1] == "free_sql_final"
    assert sum(c["step"] == "free_sql" for c in fake.calls) == 12
    assert inv.loop_steps == 12
    assert inv.answer.cause_type == "internal_business_change"


def test_at_the_time_limit_one_forced_answer_is_used(broken):
    ctx = broken(toy.DROP_NORTH_70)
    ticks = iter([0.0, 0.0, 301.0, 301.0, 301.0, 301.0])
    fake = FakeClient({"free_sql": [_sql()], "free_sql_final": [_reply()]})
    inv = run_free_sql(ALERT, ctx, fake, clock=lambda: next(ticks))
    assert [c["step"] for c in fake.calls] == ["free_sql", "free_sql_final"]
    assert inv.answer is not None


def test_a_third_search_is_refused_and_counts_as_a_step(broken):
    ctx = broken(toy.DROP_NORTH_70)
    fake = FakeClient({"free_sql": [_search("a"), _search("b"), _search("c"), _answer()]})
    inv = run_free_sql(ALERT, ctx, fake, limits=FreeSqlLimits())
    searches = [c for c in inv.tool_calls if c.tool == "search_docs"]
    assert len(searches) == 3 and "search limit" in searches[2].error
    # served searches use no step; the refused third and the answer do
    assert inv.loop_steps == 2


def test_owner_is_routed_by_code_like_b0(broken):
    ctx = broken(toy.DROP_NORTH_70)
    for pairs in ([Pair(dimension="region", segment="north")], [Pair(dimension="x", segment="y")]):
        reply = _reply(pairs=pairs)
        inv = run_free_sql(ALERT, ctx, FakeClient({"free_sql": [_answer(reply)]}))
        assert inv.answer.owners == _owners(reply, ctx, ALERT)


def test_an_unknown_cause_id_becomes_unknown_and_confidence_is_medium(broken):
    ctx = broken(toy.DROP_NORTH_70)
    inv = run_free_sql(ALERT, ctx, FakeClient({"free_sql": [_answer(_reply("made_up"))]}))
    assert inv.answer.cause_id == "unknown"
    assert inv.answer.confidence == "medium"


def test_shown_numbers_are_the_move_and_the_shown_rows(broken):
    ctx = broken(toy.DROP_NORTH_70)
    inv = run_free_sql(ALERT, ctx, FakeClient({"free_sql": [_sql(), _answer()]}))
    assert inv.evidence["ev-move"].result["values"]
    shown = [ev.result for k, ev in inv.evidence.items() if k != "ev-move"]
    assert len(shown) == 1 and len(shown[0]["rows"]) <= 50 and "row_count" in shown[0]


def test_shown_results_are_rounded_so_a_prompt_does_not_drift(broken):
    """DuckDB's parallel sums differ in the last digits from run to run (D-052); the model
    is shown 6 significant digits, as Sherlog's prompts are, so a cached run replays."""
    from agent.summary import rounded

    ctx = broken(toy.DROP_NORTH_70)
    select = "SELECT SUM(amount) / 3 AS x FROM sale_facts LIMIT 1"
    raw = ctx.con.execute(select).fetchone()[0]
    assert rounded(raw) != raw  # the raw value has more digits than are shown
    fake = FakeClient({"free_sql": [_sql(select), _answer()]})
    run_free_sql(ALERT, ctx, fake)
    shown = fake.calls[1]["user"]
    assert json.dumps(rounded(raw)) in shown and json.dumps(raw) not in shown


def test_facts_name_the_objects_and_show_the_dashboard_query(broken):
    """Sherlog's model is told what an object is and can read the dashboard through its
    tools; the free-SQL row is told the same and shown the dashboard's query (D-088)."""
    from agent.changes import changes_stage
    from agent.reconcile import dashboard_name
    from agent.record import Investigation

    ctx = broken(toy.DROP_NORTH_70)
    inv = changes_stage(Investigation(dataset=ctx.config.dataset, alert=ALERT), ctx)
    text, _ = facts(ctx, ALERT, inv)
    assert "the table for a pipeline data bug" in text
    for table in ctx.config.tables:
        assert table in text
    assert dashboard_name(ctx, "sales") in text
    query = (ctx.dashboards_dir / "sales.sql").read_text(encoding="utf-8").strip()
    assert query.splitlines()[-1].strip() in text


def test_an_unclosed_quote_is_refused_not_a_crash(broken):
    """The guard turns parse errors into refusals but not tokenizer errors; every step of this
    row is SQL, so an unclosed quote must come back as a reason (final review, I1)."""
    ctx = broken(toy.DROP_NORTH_70)
    bad = "SELECT region FROM sale_facts WHERE region = 'north LIMIT 5"
    fake = FakeClient({"free_sql": [_sql(bad), _answer()]})
    inv = run_free_sql(ALERT, ctx, fake)
    refused = [c for c in inv.tool_calls if c.error]
    assert len(refused) == 1 and refused[0].error in fake.calls[1]["user"]
    assert inv.answer.cause_type == "internal_business_change"


def test_a_database_error_is_refused_not_a_crash(broken):  # final review, M10
    ctx = broken(toy.DROP_NORTH_70)
    fake = FakeClient(
        {"free_sql": [_sql("SELECT no_such_column FROM sale_facts LIMIT 1"), _answer()]}
    )
    inv = run_free_sql(ALERT, ctx, fake)
    assert [c for c in inv.tool_calls if c.error] and inv.answer is not None
