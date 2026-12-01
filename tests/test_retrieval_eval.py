"""The retrieval eval (D-068): recall@5, stale picks and leaks, on hand-written queries."""

from datetime import date

from agent.retrieve import Hit
from evals.retrieval import RetrievalQuery, leaks, load_queries, recall_at_k, stale_pick


def hit(doc_id, stale=False, valid_from=None):
    return Hit(
        doc_id=doc_id,
        title=doc_id,
        kind="incident",
        valid_from=valid_from,
        valid_to=None,
        stale=stale,
        snippet="",
        score=1.0,
    )


def test_recall_at_k():
    hits = [hit("a"), hit("b"), hit("c")]
    assert recall_at_k(hits, ["a", "z"], k=5) == 0.5
    assert recall_at_k(hits, ["c"], k=2) == 0.0
    assert recall_at_k(hits, [], k=5) is None  # nothing to find: not scored


def test_stale_pick_is_a_stale_doc_above_a_current_relevant_one():
    assert stale_pick([hit("old", stale=True), hit("a")], ["a"])
    assert not stale_pick([hit("a"), hit("old", stale=True)], ["a"])


def test_a_leak_is_a_hit_from_after_the_week():
    week = date(2018, 1, 1)
    assert leaks([hit("x", valid_from=date(2018, 1, 9))], week) == ["x"]
    assert leaks([hit("x", valid_from=date(2018, 1, 7))], week) == []  # the week's Sunday


def test_the_queries_load_and_were_written_for_this_corpus():
    queries = load_queries()
    assert len(queries) == 30 and all(isinstance(q, RetrievalQuery) for q in queries)
    assert sum(not q.relevant for q in queries) == 3  # the asked-too-early ones
