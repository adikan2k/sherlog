"""The free-SQL v2 report (D-088): the one free_sql run joined with the saved v2 scores.
Synthetic scores only; no v2 file is read."""

import pytest

from evals.runner import RunScore
from scripts.free_sql_v2 import report

OWNERS = {"customer_state": "regional-ops", "seller_state": "marketplace"}
BUSINESS = "internal_business_change"


def _score(case, row, ok, where="seller_state = SP", owners=("marketplace",), **more):
    fields = {
        **{f: None for f in RunScore.model_fields},
        **dict.fromkeys(["where_top3", "correlated_miss", "named_two", "label_was_second"], False),
        **dict.fromkeys(["false_cause", "abstained", "escalated"], False),
        "case_id": case,
        "template": "note_picks_segment",
        "label_cause": BUSINESS,
        "b1_cause": BUSINESS,
        "b1_where": where,
        "b1_owners": list(owners),
        "cause_type_ok": ok,
        "where_top1": ok,
        "owner_ok": ok,
        "row": row,
        "run_index": 0,
        "usd": 0.01,
        "seconds": 1.0,
        "steps": 3,
        "sql_count": 2,
        "cached_calls": 0,
        "misled": None,
    }
    return RunScore.model_validate({**fields, **more})


def _saved():
    return [
        _score(c, r, ok)
        for c, ok in (("v2-a", True), ("v2-b", False))
        for r in ("b1plus", "b0", "agent", "cascade")
    ]


def _new():
    return [_score(c, "free_sql", True) for c in ("v2-a", "v2-b")]


def test_the_report_has_every_row_and_the_three_comparisons():
    text = report(_saved(), _new(), OWNERS)
    for row in ("b1plus", "b0", "agent", "cascade", "free_sql"):
        assert f"| {row} |" in text
    for other in ("agent", "b0", "b1plus"):
        assert f"| free_sql vs {other} | owner |" in text


def test_the_agent_is_also_counted_by_its_top_segment():
    saved = _saved()
    # the agent's right owner on v2-a came from a report whose top segment is another team's
    saved = [
        s.model_copy(update={"b1_where": "customer_state = SP"})
        if (s.row, s.case_id) == ("agent", "v2-a")
        else s
        for s in saved
    ]
    text = report(saved, _new(), OWNERS)
    assert "counted by the report's top segment (F-029)" in text
    line = next(ln for ln in text.splitlines() if ln.startswith("| agent, by its top segment |"))
    assert "0.00" in line  # v2-a recounted wrong, v2-b wrong anyway


def test_the_report_says_the_validities_differ_in_kind():
    text = report(_saved(), _new(), OWNERS)
    assert "typed numbers against what it was shown" in text
    assert "not the same measure" in text


def test_new_scores_must_be_free_sql_only():
    with pytest.raises(ValueError, match="free_sql"):
        report(_saved(), [*_new(), _score("v2-a", "agent", True)], OWNERS)


@pytest.mark.parametrize(
    ("owner", "where", "expected"),
    [
        ((-0.20, -0.35, -0.05), (-0.15, -0.30, -0.02), "structure wins"),
        ((-0.05, -0.20, +0.10), (+0.02, -0.12, +0.16), "as well"),
        ((+0.20, +0.05, +0.35), (-0.05, -0.20, +0.10), "loss"),
        ((-0.20, -0.35, -0.05), (+0.02, -0.12, +0.16), "mixed"),
        ((-0.20, -0.35, -0.05), (+0.25, +0.10, +0.40), "loss"),
    ],
)
def test_the_reading_follows_d088(owner, where, expected):
    from scripts.free_sql_v2 import reading

    def diff(t):
        return dict(zip(("mean", "low", "high"), t, strict=True))

    assert reading(diff(owner), diff(where)) == expected


def test_the_report_states_the_reading():
    text = report(_saved(), _new(), OWNERS)
    assert "Reading (D-088):" in text


def test_the_report_counts_how_runs_ended():  # final review, M8
    text = report(_saved(), _new(), OWNERS, stops={"answered": 5, "limit": 1}, abstained=0)
    assert "| answered | 5 |" in text and "| limit | 1 |" in text
    assert "Runs that abstained: 0" in text
