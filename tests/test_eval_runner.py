"""The eval runner and its statistics, on the toy north drop with scripted models (D-039)."""

import json
from contextlib import nullcontext

import pytest

from agent.agent_classify import ClassProposal
from agent.draft import Draft
from agent.hypothesize import HypothesisSet
from agent.llm import Budget, FakeClient
from agent.paths import base_db
from agent.record import Alert, Pair
from evals.b0 import B0Reply
from evals.recipes import Case, Labels
from evals.runner import Job, RunScore, eval_report, evaluate
from evals.stats import bootstrap_ci, paired_ci, per_case_means
from tests import toy
from tests.agent_steps import proposed, step

NORTH = Pair(dimension="region", segment="north")
ECHOES = [Pair(dimension="channel", segment="web"), Pair(dimension="channel", segment="app")]


def test_bootstrap_is_seeded_and_brackets_the_mean():
    values = [1, 0, 1, 1, 0, 1, 1, 1, 0, 1]
    first, second = bootstrap_ci(values), bootstrap_ci(values)
    assert first == second
    mean, low, high = first
    assert mean == pytest.approx(0.7) and low < mean < high and 0 <= low and high <= 1


def test_paired_ci_of_equal_lists_is_zero():
    assert paired_ci([1, 0, 1], [1, 0, 1]) == (0.0, 0.0, 0.0)


def score(case_id, run_index, ok, row="agent"):
    return RunScore(
        case_id=case_id,
        template="t",
        label_cause="no_real_change",
        b1_cause=None,
        b1_where=None,
        b1_owners=[],
        cause_type_ok=ok,
        where_top1=ok,
        where_top3=ok,
        correlated_miss=False,
        mechanism_ok=None,
        owner_ok=ok,
        named_two=False,
        label_was_second=False,
        why_ok=None,
        false_cause=False,
        abstained=False,
        costly_error=None,
        row=row,
        run_index=run_index,
        usd=0.0,
        seconds=0.0,
        steps=0,
        sql_count=0,
        validity=None,
    )


def test_runs_average_before_bootstrap():
    scores = [
        score("a", 0, True),
        score("a", 1, False),
        score("a", 2, False),
        *[score("b", i, True) for i in range(3)],
    ]
    assert per_case_means(scores, "cause_type_ok") == {"a": pytest.approx(1 / 3), "b": 1.0}


def agent_script():
    return {
        "hypothesize": [
            HypothesisSet(hypotheses=[proposed([NORTH], "north"), proposed(ECHOES, "echo")])
        ],
        "test_loop": [
            step("call_tool", "segment_history", {"dimension": "region", "segment": "north"}),
            step("finish"),
        ],
        "classify": [
            ClassProposal(cause_type="internal_business_change", object=None, cause_id="unknown")
        ],
        "draft": [Draft(text="Sales moved {ev:baseline.change}.")],
    }


class ChargingFake(FakeClient):
    """A scripted client that charges the shared budget a fixed amount per call."""

    def __init__(self, script, budget, usd):
        super().__init__(script)
        self.budget, self.usd = budget, usd

    def complete(self, schema, system, user, *, step):
        self.budget.charge(self.usd)
        return super().complete(schema, system, user, step=step)


def make_llm(usd=0.0):
    def make(row, run_index, budget):
        if row == "b0":
            reply = B0Reply(
                cause_type="internal_business_change",
                object=None,
                pairs=[NORTH],
                cause_id="unknown",
                text="Sales fell 29.8% and north fell 3 points.",
            )
            return ChargingFake({"b0": [reply]}, budget, usd)
        return ChargingFake(agent_script(), budget, usd)

    return make


@pytest.fixture
def jobs(broken):
    ctx = broken(toy.DROP_NORTH_70)
    case = Case(
        id="toy-001",
        dataset="toy",
        split="dev",
        template="segment_drop",
        seed="s",
        alert=Alert(metric="sales", week_start=toy.WEEK25),
        params={},
        labels=Labels(
            cause_type="internal_business_change",
            owner=["regional-sales"],
            where=[NORTH],
            why="unknown",
        ),
    )
    return [Job(case=case, open=lambda: nullcontext(ctx))]


ROWS = ["b1plus", "b0", "agent", "ablation"]


def test_eval_with_fake_client_produces_every_row(jobs, tmp_path):
    result = evaluate(
        jobs, ROWS, runs=2, make_llm=make_llm(), budget=Budget(10.0), runs_dir=tmp_path
    )
    assert sorted((s.row, s.run_index) for s in result.scores) == [
        ("ablation", 0),
        ("ablation", 1),
        ("agent", 0),
        ("agent", 1),
        ("b0", 0),
        ("b0", 1),
        ("b1plus", 0),
    ]
    assert result.stopped is None
    agent = next(s for s in result.scores if s.row == "agent")
    assert agent.cause_type_ok and agent.validity == 1.0 and agent.steps == 2
    b0 = next(s for s in result.scores if s.row == "b0")
    assert b0.validity is not None and b0.validity < 1.0  # "3 points" is not in its table
    report = eval_report(result)
    for row in ROWS:
        assert f"| {row} |" in report
    assert "agent vs b1plus" in report and "set on these development cases" in report


def test_budget_stops_the_eval_cleanly(jobs, tmp_path):
    # each call costs $1 against a $5 budget: B0 run 0 (1 call) and agent run 0 (6 calls) finish,
    # then the runner sees the budget spent and starts nothing more
    result = evaluate(
        jobs, ROWS, runs=3, make_llm=make_llm(usd=1.0), budget=Budget(5.0), runs_dir=tmp_path
    )
    assert result.stopped is not None and "budget" in result.stopped
    assert {(s.row, s.run_index) for s in result.scores} == {("b1plus", 0), ("b0", 0), ("agent", 0)}
    assert "stopped" in eval_report(result).lower()


def test_parallel_eval_matches_serial(broken, tmp_path):  # D-060
    import dataclasses

    ctx = broken(toy.DROP_NORTH_70)
    case = Case(
        id="toy-000",
        dataset="toy",
        split="dev",
        template="segment_drop",
        seed="s",
        alert=Alert(metric="sales", week_start=toy.WEEK25),
        params={},
        labels=Labels(
            cause_type="internal_business_change",
            owner=["regional-sales"],
            where=[NORTH],
            why="unknown",
        ),
    )
    # four cases on one world; each run gets its own cursor, as each real run opens its own
    many = [
        Job(
            case=case.model_copy(update={"id": f"toy-00{i}"}),
            open=lambda: nullcontext(dataclasses.replace(ctx, con=ctx.con.cursor())),
        )
        for i in range(4)
    ]

    def keys(result):
        return [
            (s.case_id, s.row, s.run_index, s.cause_type_ok, s.steps, s.validity)
            for s in result.scores
        ]

    serial = evaluate(many, ROWS, 2, make_llm(), Budget(10.0), tmp_path / "a")
    parallel = evaluate(many, ROWS, 2, make_llm(), Budget(10.0), tmp_path / "b", workers=4)
    assert keys(parallel) == keys(serial)  # same scores, in the same (plan) order
    logged = [json.loads(line) for line in (tmp_path / "b" / "scores.jsonl").open()]
    assert [(r["case_id"], r["row"], r["run_index"]) for r in logged] == [
        k[:3] for k in keys(serial)
    ]


def test_parallel_budget_stops_cleanly(jobs, broken, tmp_path):  # D-060
    import dataclasses

    ctx = broken(toy.DROP_NORTH_70)
    many = [
        Job(
            case=jobs[0].case.model_copy(update={"id": f"toy-00{i}"}),
            open=lambda: nullcontext(dataclasses.replace(ctx, con=ctx.con.cursor())),
        )
        for i in range(4)
    ]
    result = evaluate(
        many, ROWS, 3, make_llm(usd=1.0), Budget(5.0), tmp_path, workers=4
    )  # $1 a call against $5; this fake charges without refusing, so only the check
    # before each run starts is exercised (the refusing case: the test below, review I5)
    assert result.stopped is not None and "budget" in result.stopped
    assert all(s.steps == 2 for s in result.scores if s.row == "agent")
    assert len([s for s in result.scores if s.row != "b1plus"]) < 4 * 3 * 3


def test_eval_cli_refuses_model_rows_without_api(monkeypatch, capsys):
    from evals.cli import main

    monkeypatch.delenv("SHERLOG_ALLOW_API", raising=False)
    monkeypatch.setattr("evals.cli.load_env", lambda: None)
    code = main(
        ["eval", "--dataset", "olist", "--split", "dev", "--rows", "agent", "--max-usd", "1"]
    )
    assert code == 2 and "SHERLOG_ALLOW_API" in capsys.readouterr().err


def test_report_has_a_table_by_case_family():  # D-059
    from evals.runner import EvalResult, family

    assert family("segment_drop_traced", "internal_business_change") == "business, traced"
    assert family("two_dim_drop", "internal_business_change") == "business, no trace"
    assert family("red_herring_trace", "no_real_change") == "red herring"
    assert family("nothing_happened", "no_real_change") == "quiet week"
    assert family("missing_day", "pipeline_data_bug") == "pipeline_data_bug"

    def score(case, template, row, ok):
        return RunScore.model_validate(
            {
                **{f: None for f in RunScore.model_fields},
                **dict.fromkeys(
                    ["where_top3", "correlated_miss", "named_two", "label_was_second"], False
                ),
                **dict.fromkeys(["false_cause", "abstained"], False),
                "b1_owners": [],
                "case_id": case,
                "template": template,
                "label_cause": "internal_business_change",
                "cause_type_ok": ok,
                "where_top1": ok,
                "owner_ok": ok,
                "row": row,
                "run_index": 0,
                "usd": 0.0,
                "seconds": 0.0,
                "steps": 0,
                "sql_count": 0,
                "cached_calls": 0,
                "escalated": False,
            }
        )

    scores = [
        score("c1", "segment_drop_traced", "b1plus", False),
        score("c1", "segment_drop_traced", "agent", True),
        score("c2", "segment_drop", "b1plus", True),
        score("c2", "segment_drop", "agent", True),
    ]
    text = eval_report(
        EvalResult(scores=scores, stopped=None, rows=["b1plus", "agent"], runs=1, spent=0)
    )
    assert "By case family" in text
    assert "| business, traced | 1 | 0.00 | 1.00 |" in text


class RefusingFake(FakeClient):
    """Checks the budget before each call, as the real client does, and refuses."""

    def __init__(self, script, budget, usd):
        super().__init__(script)
        self.budget, self.usd = budget, usd

    def complete(self, schema, system, user, *, step):
        from agent.llm import BudgetExceeded

        if self.budget.would_exceed(self.usd):
            self.budget.exhausted = True
            raise BudgetExceeded("no money")
        self.budget.charge(self.usd)
        return super().complete(schema, system, user, step=step)


def test_parallel_budget_keeps_finished_runs_and_reports_every_dropped_one(
    jobs, broken, tmp_path
):  # review I4, I5
    import dataclasses

    ctx = broken(toy.DROP_NORTH_70)
    many = [
        Job(
            case=jobs[0].case.model_copy(update={"id": f"toy-00{i}"}),
            open=lambda: nullcontext(dataclasses.replace(ctx, con=ctx.con.cursor())),
        )
        for i in range(4)
    ]

    def make(row, run_index, budget):
        return RefusingFake(agent_script(), budget, 1.0)

    # two at a time, $1 a call, about 6 calls a run: the first two finish, later ones are cut
    result = evaluate(many, ["agent"], 3, make, Budget(15.0), tmp_path, workers=2)
    assert result.stopped is not None and "left out" in result.stopped
    # a kept run is whole: none of its calls was refused
    assert result.scores and all(s.steps == 2 and s.cause_type_ok for s in result.scores)
    dropped = int(result.stopped.split(" run(s) cut short")[0].rsplit(" ", 1)[-1])
    assert dropped >= 1


# --- D-074: error kinds, triage, trace form and confidence in the report ------------------


def kind_score(case, row, label, said, **more):
    fields = {
        **{f: None for f in RunScore.model_fields},
        **dict.fromkeys(["where_top3", "correlated_miss", "named_two", "label_was_second"], False),
        **dict.fromkeys(["false_cause", "abstained", "escalated"], False),
        "b1_owners": [],
        "case_id": case,
        "template": "t",
        "label_cause": label,
        "b1_cause": said,
        "cause_type_ok": label == said,
        "where_top1": label == said,
        "owner_ok": label == said,
        "row": row,
        "run_index": 0,
        "usd": 0.0,
        "seconds": 0.0,
        "steps": 0,
        "sql_count": 0,
        "cached_calls": 0,
    }
    return RunScore.model_validate({**fields, **more})


def kinds_report(scores):
    from evals.runner import EvalResult

    return eval_report(
        EvalResult(scores=scores, stopped=None, rows=["b1plus", "agent"], runs=1, spent=0)
    )


def test_report_shows_error_kinds_and_triage():
    business, quiet, bug = "internal_business_change", "no_real_change", "pipeline_data_bug"
    text = kinds_report(
        [
            kind_score("c1", "b1plus", business, quiet),  # a missed change
            kind_score("c1", "agent", business, business),
            kind_score("c2", "b1plus", quiet, business),  # a false alarm
            kind_score("c2", "agent", quiet, quiet),
            kind_score("c3", "b1plus", bug, bug),
            kind_score("c3", "agent", bug, business, costly_error="bug_as_business"),
        ]
    )
    assert "**Error kinds and triage**" in text
    one, none = "1.00 [1.00, 1.00]", "0.00 [0.00, 0.00]"
    # triage (all 3) | false alarms (1 quiet) | missed (2 real) | bug as business | business as bug
    assert (
        f"| b1plus | {one} (3) | {one} (1) | 0.50 [0.00, 1.00] (2) | {none} (1) | {none} (2) |"
        in text
    )
    assert f"| {none} (1) | {none} (2) | {one} (1) | {none} (2) |" in text  # the agent's row
    assert "| agent vs b1plus | triage |" in text
    assert "not the false-alarm rate" in text  # the note on the old "false causes" column


def test_report_splits_traced_cases_by_trace_form():
    business = "internal_business_change"

    def traced(case, row, said, form):
        return kind_score(
            case, row, business, said, template="segment_drop_traced", trace_form=form
        )

    text = kinds_report(
        [
            traced("c1", "b1plus", business, "names"),
            traced("c1", "agent", business, "names"),
            traced("c2", "b1plus", "no_real_change", "paraphrase"),
            traced("c2", "agent", business, "paraphrase"),
        ]
    )
    assert "**Traced business changes, by how the entry names the segment**" in text
    assert "| names | 1 | 1.00 | 1.00 | 1.00 | 1.00 |" in text
    assert "| paraphrase | 1 | 0.00 | 1.00 | 0.00 | 1.00 |" in text


def test_report_shows_accuracy_by_stated_confidence():
    business = "internal_business_change"
    text = kinds_report(
        [
            kind_score("c1", "b1plus", business, business),
            kind_score("c1", "agent", business, business, confidence="high"),
            kind_score("c2", "b1plus", business, business),
            kind_score("c2", "agent", business, "no_real_change", confidence="high"),
            kind_score("c3", "b1plus", business, business),
            kind_score("c3", "agent", business, business, confidence="low"),
        ]
    )
    assert "**Cause type by stated confidence**" in text
    assert "| agent | high | 2 | 0.50 |" in text
    assert "| agent | low | 1 | 1.00 |" in text
    assert "| b1plus | high" not in text  # a rule row states no confidence


def test_a_report_without_traces_or_confidence_leaves_those_tables_out():
    text = kinds_report([kind_score("c1", "b1plus", "no_real_change", "no_real_change")])
    assert "by how the entry names" not in text and "by stated confidence" not in text


def test_report_pairs_the_cascade_with_the_agent_and_b1plus():  # D-075
    from evals.runner import EvalResult

    business = "internal_business_change"
    scores = [
        kind_score(case, row, business, business)
        for case in ("c1", "c2")
        for row in ("b1plus", "agent", "cascade")
    ]
    rows = ["b1plus", "agent", "cascade"]
    text = eval_report(EvalResult(scores=scores, stopped=None, rows=rows, runs=1, spent=0))
    for other in ("agent", "b1plus"):
        for name in ("cause type", "where top 1", "owner", "triage"):
            assert f"| cascade vs {other} | {name} | +0.00 [+0.00, +0.00] |" in text


def test_crash_summary_shows_counts_and_errors_and_no_score():  # D-076: the shake-out
    from evals.runner import EvalResult, crash_summary

    business = "internal_business_change"
    scores = [
        kind_score("c1", "agent", business, business),
        kind_score("c2", "agent", business, None, error="KeyError: 'x'"),
        kind_score("c3", "agent", business, None, error="KeyError: 'x'"),
        kind_score("c1", "b1plus", business, "no_real_change"),
    ]
    result = EvalResult(scores=scores, stopped=None, rows=["b1plus", "agent"], runs=1, spent=0)
    text = crash_summary(result)
    assert "| b1plus | 1 | 0 |" in text and "| agent | 3 | 2 |" in text
    assert text.count("KeyError: 'x'") == 1  # each distinct error once
    for leak in ("0.33", "0.00", "cause", business, "no_real_change", "c1", "c2"):
        assert leak not in text, leak


def test_crash_summary_says_when_the_budget_stopped_the_run():
    from evals.runner import EvalResult, crash_summary

    result = EvalResult(
        scores=[], stopped="stopped: the $1.00 budget was reached", rows=[], runs=1, spent=1
    )
    assert "stopped: the $1.00 budget was reached" in crash_summary(result)


# --- D-086: the v2 families, misled, and owner by family -------------------------------


def test_the_v2_templates_are_their_own_families():
    from evals.runner import family

    assert family("note_picks_segment", "internal_business_change") == "v2: which segment"
    assert family("note_explains", "internal_business_change") == "v2: the note explains it"
    assert family("decoy_note", "internal_business_change") == "v2: decoy note"
    assert family("quiet_loud_note", "no_real_change") == "v2: quiet week, loud note"


def test_a_v2_report_shows_misled_and_owner_by_family():
    business = "internal_business_change"
    scores = [
        kind_score("d1", "b1plus", business, business, template="decoy_note", misled=True),
        kind_score("d1", "agent", business, business, template="decoy_note", misled=False),
    ]
    text = kinds_report(scores)
    assert "misled by the note" in text
    assert "b1plus owner" in text and "agent owner" in text


def test_a_report_without_v2_cases_is_unchanged():
    business = "internal_business_change"
    text = kinds_report([kind_score("c1", "b1plus", business, business)])
    assert "misled" not in text and "b1plus owner" not in text


def test_a_v2_report_shows_earned_and_lucky_for_model_rows_only():
    business = "internal_business_change"
    scores = [
        kind_score("d1", "b1plus", business, business, template="decoy_note", misled=False),
        kind_score(
            "d1", "agent", business, business, template="decoy_note", misled=False, earned=False
        ),
        kind_score(
            "d2", "agent", business, business, template="note_explains", misled=None, earned=True
        ),
    ]
    text = kinds_report(scores)
    lines = text.splitlines()
    at = next(i for i, line in enumerate(lines) if "misled by the note" in line)
    assert "earned: right and proven" in lines[at] and "lucky guesses" in lines[at]
    kinds = lines[at:]
    b1 = next(line for line in kinds if line.startswith("| b1plus |"))
    assert b1.rstrip(" |").endswith("n/a | n/a")  # rules run no put-it-back test
    agent = next(line for line in kinds if line.startswith("| agent |"))
    assert "0.50" in agent  # one of two right answers was earned


def test_the_noticed_missed_split_follows_b1plus_on_planted_cases():
    from evals.runner import noticed_split

    business, quiet = "internal_business_change", "no_real_change"

    def s(case, row, said, owner_ok, earned=False):
        return kind_score(case, row, business, said, owner_ok=owner_ok, earned=earned)

    scores = [
        s("n1", "b1plus", business, True),  # noticed by the rules
        s("n1", "agent", business, True),
        s("m1", "b1plus", quiet, False),  # missed by the rules
        s("m1", "agent", business, True),
        s("m2", "b1plus", quiet, False),
        s("m2", "agent", quiet, False),
        kind_score("q1", "b1plus", quiet, quiet),  # nothing planted: earned None, left out
        kind_score("q1", "agent", quiet, quiet),
    ]
    text = "\n".join(noticed_split(scores, "agent"))
    assert "| noticed | 1 | 1.00 | 1.00 | +0.00" in text
    assert "| missed | 2 | 0.50 | 0.00 | +0.50" in text


# --- the free-SQL row (D-088) --------------------------------------------------------------


def test_free_sql_is_a_model_row_run_like_b0(jobs, tmp_path):
    from evals.free_sql import FreeSqlStep
    from evals.runner import MODEL_ROWS

    assert "free_sql" in MODEL_ROWS
    reply = B0Reply(
        cause_type="internal_business_change",
        object=None,
        pairs=[NORTH],
        cause_id="unknown",
        text="North fell 71% (the move: -0.25).",
    )
    answer = FreeSqlStep(action="answer", select=None, query=None, answer=reply)
    result = evaluate(
        jobs,
        ["free_sql"],
        runs=2,
        make_llm=lambda row, i, budget: FakeClient({"free_sql": [answer]}),
        budget=Budget(10.0),
        runs_dir=tmp_path,
    )
    assert sorted((s.row, s.run_index) for s in result.scores) == [("free_sql", 0), ("free_sql", 1)]
    assert all(s.error is None and s.cause_type_ok for s in result.scores)


def test_free_sql_validity_reads_what_it_was_shown():
    from agent.record import Answer, Evidence, Investigation
    from evals.runner import _validity
    from evals.validity import typed_validity

    text = "Sales fell to 120 from 400; north had 3 rows."
    shown = {"rows": [["north", 3]], "row_count": 1}
    inv = Investigation(
        dataset="toy",
        alert=Alert(metric="sales", week_start=toy.WEEK25),
        answer=Answer(
            cause_type="internal_business_change",
            object=None,
            pairs=[],
            cause_id="unknown",
            mechanism=None,
            owners=[],
            confidence="medium",
            text=text,
        ),
        evidence={
            "ev-move": Evidence(label="m", queries=[], result={"values": [120.0, 400.0]}),
            "ev-2": Evidence(label="q", queries=["SELECT 1"], result=shown),
        },
    )
    assert _validity("free_sql", inv) == typed_validity(text, [[120.0, 400.0], shown]) == 1.0


def test_free_sql_shows_na_for_earned_and_lucky():
    from evals.runner import EvalResult

    business = "internal_business_change"
    scores = [
        kind_score("d1", row, business, business, template="decoy_note", misled=False, earned=False)
        for row in ("b1plus", "agent", "free_sql")
    ]
    text = eval_report(
        EvalResult(
            scores=scores, stopped=None, rows=["b1plus", "agent", "free_sql"], runs=1, spent=0
        )
    )
    lines = text.splitlines()
    at = next(i for i, line in enumerate(lines) if "misled by the note" in line)
    row = next(line for line in lines[at:] if line.startswith("| free_sql |"))
    assert row.rstrip(" |").endswith("n/a | n/a")


def test_free_sql_is_compared_with_agent_b0_and_b1plus():
    from evals.runner import EvalResult

    business = "internal_business_change"
    rows = ["b1plus", "b0", "agent", "free_sql"]
    scores = [kind_score(c, r, business, business) for c in ("c1", "c2") for r in rows]
    text = eval_report(EvalResult(scores=scores, stopped=None, rows=rows, runs=1, spent=0))
    for other in ("agent", "b0", "b1plus"):
        assert f"| free_sql vs {other} | owner |" in text


# F-036: this builds real jobs, so it opens the database, which CI does not have
@pytest.mark.skipif(not base_db("olist").exists(), reason="Olist database not loaded")
def test_eval_cases_option_keeps_only_the_named_cases(monkeypatch, capsys):
    from evals import cli

    seen = {}

    def fake_run_eval(jobs, rows, *a, **k):
        seen["ids"] = sorted(j.case.id for j in jobs)
        raise SystemExit(0)

    monkeypatch.setattr(cli, "run_eval", fake_run_eval)
    monkeypatch.setattr(cli, "load_env", lambda: None)
    with pytest.raises(SystemExit):
        cli.main(
            [
                "eval",
                "--dataset",
                "olist",
                "--split",
                "dev",
                "--rows",
                "b1plus",
                "--cases",
                "dev-001,dev-006",
                "--max-usd",
                "0",
            ]
        )
    assert seen["ids"] == ["dev-001", "dev-006"]


def test_eval_cases_option_refuses_an_unknown_id(monkeypatch, capsys):
    from evals import cli

    monkeypatch.setattr(cli, "load_env", lambda: None)
    code = cli.main(
        [
            "eval",
            "--dataset",
            "olist",
            "--split",
            "dev",
            "--rows",
            "b1plus",
            "--cases",
            "dev-001,dev-999",
            "--max-usd",
            "0",
        ]
    )
    assert code == 2 and "dev-999" in capsys.readouterr().err


def test_a_free_sql_run_saves_its_record_for_audit(jobs, tmp_path):
    from evals.free_sql import FreeSqlStep

    reply = B0Reply(
        cause_type="internal_business_change",
        object=None,
        pairs=[NORTH],
        cause_id="unknown",
        text="North fell.",
    )
    answer = FreeSqlStep(action="answer", select=None, query=None, answer=reply)
    evaluate(
        jobs,
        ["free_sql"],
        runs=1,
        make_llm=lambda row, i, budget: FakeClient({"free_sql": [answer]}),
        budget=Budget(10.0),
        runs_dir=tmp_path,
    )
    saved = tmp_path / "toy" / "toy-001_free_sql_r0.json"
    assert saved.is_file() and '"ev-move"' in saved.read_text(encoding="utf-8")


def test_b1plus_scan_is_a_rule_row_that_scans_the_shortlist(jobs, tmp_path):  # D-091
    from evals.runner import COMPARE, NO_PROOF_ROWS, RULE_ROWS

    assert "b1plus_scan" in RULE_ROWS and "b1plus_scan" in NO_PROOF_ROWS
    assert ("b1plus_scan", "b1plus") in COMPARE
    result = evaluate(
        jobs,
        ["b1plus_scan"],
        runs=3,
        make_llm=lambda row, i, budget: FakeClient({}),
        budget=Budget(10.0),
        runs_dir=tmp_path,
    )
    assert [(s.row, s.run_index, s.error) for s in result.scores] == [("b1plus_scan", 0, None)]
    saved = json.loads((tmp_path / "toy" / "toy-001_b1plus_scan_r0.json").read_text("utf-8"))
    assert saved["columns"] == {
        "how": "scan",
        "columns": ["region", "channel", "is_late"],
        "fallback": False,
        "reasons": {},
    }


def test_b1plus_pick_is_a_model_row_that_records_the_pick(jobs, tmp_path):  # D-091
    from agent.pick import PickedColumn, PickReply
    from evals.runner import COMPARE, MODEL_ROWS, NO_PROOF_ROWS

    assert "b1plus_pick" in MODEL_ROWS and "b1plus_pick" in NO_PROOF_ROWS
    assert {("b1plus_pick", "b1plus_scan"), ("b1plus_pick", "b1plus")} <= set(COMPARE)
    reply = PickReply(columns=[PickedColumn(name="region", category="geography", reason="r")])
    result = evaluate(
        jobs,
        ["b1plus_pick"],
        runs=2,
        make_llm=lambda row, i, budget: ChargingFake({"pick": [reply]}, budget, 0.01),
        budget=Budget(10.0),
        runs_dir=tmp_path,
    )
    assert sorted((s.row, s.run_index) for s in result.scores) == [
        ("b1plus_pick", 0),
        ("b1plus_pick", 1),
    ]
    assert all(s.error is None and s.where_top1 for s in result.scores)
    assert result.spent == pytest.approx(0.02)  # one pick call per run
    saved = json.loads((tmp_path / "toy" / "toy-001_b1plus_pick_r1.json").read_text("utf-8"))
    assert saved["columns"]["how"] == "pick" and saved["columns"]["columns"] == ["region"]
    assert saved["columns"]["reasons"] == {"region": "r"}


def test_the_column_rows_are_compared_with_each_other_and_the_hand_list():  # D-091
    from evals.runner import EvalResult

    business = "internal_business_change"
    rows = ["b1plus", "b1plus_scan", "b1plus_pick"]
    scores = [kind_score(c, r, business, business) for c in ("c1", "c2") for r in rows]
    text = eval_report(EvalResult(scores=scores, stopped=None, rows=rows, runs=1, spent=0))
    for pair in ("b1plus_pick vs b1plus_scan", "b1plus_pick vs b1plus", "b1plus_scan vs b1plus"):
        assert f"| {pair} | where top 1 |" in text, pair


def test_the_eval_cli_knows_the_column_rows_but_does_not_run_them_by_default():  # D-091
    from evals.cli import DEFAULT_ROWS, ROWS

    assert {"b1plus_scan", "b1plus_pick"} <= set(ROWS)
    assert not {"b1plus_scan", "b1plus_pick"} & set(DEFAULT_ROWS)


def test_agent_pick_runs_the_agent_on_the_models_pick(jobs, tmp_path):  # D-091, reported only
    from agent.pick import PickedColumn, PickReply
    from evals.cli import DEFAULT_ROWS, ROWS
    from evals.runner import COMPARE, MODEL_ROWS

    assert "agent_pick" in MODEL_ROWS and "agent_pick" in ROWS
    assert "agent_pick" not in DEFAULT_ROWS
    assert ("agent_pick", "b1plus_pick") in COMPARE
    reply = PickReply(columns=[PickedColumn(name="region", category="geography", reason="r")])
    script = {**agent_script(), "pick": [reply]}
    result = evaluate(
        jobs,
        ["agent_pick"],
        runs=1,
        make_llm=lambda row, i, budget: ChargingFake(script, budget, 0.0),
        budget=Budget(10.0),
        runs_dir=tmp_path,
    )
    (s,) = result.scores
    assert s.error is None and s.cause_type_ok and s.validity == 1.0 and s.steps == 2
    saved = json.loads((tmp_path / "toy" / "toy-001_agent_pick_r0.json").read_text("utf-8"))
    assert saved["columns"] == {
        "how": "pick",
        "columns": ["region"],
        "fallback": False,
        "reasons": {"region": "r"},
    }
