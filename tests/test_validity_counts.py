"""Validity with its counts (D-093): only runs that cited evidence have a score."""

import json

from evals.runner import RunScore
from scripts.validity_counts import counts, report


def score(case, i, validity, cause, row="agent", abstained=False):
    return RunScore.model_construct(
        case_id=case, run_index=i, row=row, validity=validity, b1_cause=cause, abstained=abstained
    )


SCORES = [
    score("c1", 0, 1.0, "internal_business_change"),
    score("c1", 1, None, "no_real_change"),
    score("c2", 0, None, None, abstained=True),
    score("c2", 0, 0.5, "external_event", row="b0"),  # another row: not counted
]


def test_counts_only_the_agent_runs_that_cited_evidence(tmp_path):
    def record(name, rerun):
        (tmp_path / name).write_text(json.dumps({"adjudication": {"rerun": rerun}}), "utf-8")

    record("c1_agent_r0.json", {"ev-1": True, "ev-2": False})
    record("c1_agent_r1.json", {})  # c2's record was not kept
    c = counts(SCORES, tmp_path)
    assert (c.runs, c.cited, c.lowest) == (3, 1, 1.0)
    assert c.uncited == {"no_real_change": 1, "abstained": 1}
    assert (c.evidence, c.matched) == (2, 1)


def test_without_records_the_evidence_counts_are_not_given():
    c = counts(SCORES)
    assert c.evidence is None and c.matched is None
    line = "| v4 | 3 | 1 | 1.00 | n/a | n/a | abstained 1, no real change 1 |"
    assert line in report([("v4", c)])
