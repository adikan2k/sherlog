from agent.record import Answer, Attribution, Classification, Pair, RankedItem, Routing
from evals.recipes import Labels, WherePair
from evals.score import score_case, scoreboard
from tests.test_classify import check, investigation
from tests.test_recipes import a_case

NORTH = WherePair(dimension="region", segment="north")
WEB = WherePair(dimension="channel", segment="web")


def business_labels(**changes):
    fields = {
        "cause_type": "internal_business_change",
        "owner": ["regional-sales"],
        "where": [NORTH],
        "correlated": [WEB],
        "why": "unknown",
    }
    return Labels(**(fields | changes))


def result(
    cause="internal_business_change",
    ranked=(),
    owners=("regional-sales",),
    mechanism=None,
    checks=(),
    obj=None,
):
    inv = investigation(checks=checks)
    items = [
        RankedItem(dimension=d, segment=s, explained_share=0.5, surprise=0.1) for d, s in ranked
    ]
    inv = inv.model_copy(
        update={
            "classification": Classification(cause_type=cause, object=obj, rule="test"),
            "attribution": Attribution(
                ranked=items, mechanism=mechanism, direction_agrees=True, note=None, evidence=[]
            )
            if ranked
            else None,
            "routing": Routing(owners=list(owners), reason="test"),
        }
    )
    # Week 2: the scorer reads only the answer (D-032), so build it from the same parts
    answer = Answer(
        cause_type=cause,
        object=obj,
        pairs=[Pair(dimension=d, segment=s) for d, s in ranked],
        cause_id=None,
        mechanism=mechanism,
        owners=list(owners),
        confidence=None,
        text=None,
    )
    return inv.model_copy(update={"answer": answer})


def score(labels, inv, template="segment_drop"):
    return score_case(a_case(labels=labels, template=template), inv)


def test_top1_hit():
    s = score(business_labels(), result(ranked=[("region", "north"), ("channel", "web")]))
    assert s.cause_type_ok and s.where_top1 and s.where_top3 and s.owner_ok
    assert not s.correlated_miss and s.costly_error is None


def test_top3_needs_every_labelled_pair():
    labels = business_labels(where=[NORTH, WEB], correlated=[])
    s = score(labels, result(ranked=[("region", "north"), ("region", "south"), ("price", "low")]))
    assert s.where_top1 and not s.where_top3
    s = score(labels, result(ranked=[("region", "south"), ("region", "north"), ("channel", "web")]))
    assert not s.where_top1 and s.where_top3


def test_correlated_miss_is_counted_not_credited():
    s = score(business_labels(), result(ranked=[("channel", "web"), ("region", "north")]))
    assert not s.where_top1 and s.correlated_miss and s.where_top3


def test_mix_needs_the_mechanism():
    labels = business_labels(mechanism="mix", correlated=[])
    within = score(labels, result(ranked=[("region", "north")], mechanism="within"))
    assert not within.where_top1 and within.mechanism_ok is False
    mix = score(labels, result(ranked=[("region", "north")], mechanism="mix"))
    assert mix.where_top1 and mix.mechanism_ok is True
    assert score(business_labels(), result(ranked=[("region", "north")])).mechanism_ok is None


def test_data_bug_where():
    labels = Labels(
        cause_type="pipeline_data_bug",
        owner=["shop-data"],
        where_table="sales",
        where_check="completeness",
        why="missing_load",
    )
    hit = result(
        cause="pipeline_data_bug", owners=["shop-data"], checks=[check(False)], obj="sales"
    )
    assert score(labels, hit, "missing_day").where_top1
    wrong_check = result(
        cause="pipeline_data_bug",
        owners=["shop-data"],
        checks=[check(False, kind="units")],
        obj="sales",
    )
    assert not score(labels, wrong_check, "missing_day").where_top1


def test_nothing_happened():
    labels = Labels(cause_type="no_real_change", owner=[], why="none")
    s = score(labels, result(cause="no_real_change", owners=()), "nothing_happened")
    assert s.cause_type_ok and s.where_top1 and s.owner_ok
    s = score(
        labels,
        result(cause="internal_business_change", ranked=[("region", "north")]),
        "nothing_happened",
    )
    assert not s.cause_type_ok and not s.where_top1 and not s.owner_ok


def test_owner_first_name_only():
    s = score(
        business_labels(),
        result(ranked=[("region", "north")], owners=["digital", "regional-sales"]),
    )
    assert not s.owner_ok and s.named_two and s.label_was_second


def test_named_two_and_label_first_is_a_hit():
    s = score(
        business_labels(),
        result(ranked=[("region", "north")], owners=["regional-sales", "digital"]),
    )
    assert s.owner_ok and s.named_two and not s.label_was_second


def test_bug_as_business():
    labels = Labels(
        cause_type="pipeline_data_bug",
        owner=["shop-data"],
        where_table="sales",
        where_check="completeness",
        why="missing_load",
    )
    assert score(labels, result(), "missing_day").costly_error == "bug_as_business"
    assert (
        score(labels, result(cause="no_real_change", owners=()), "missing_day").costly_error
        == "bug_as_business"
    )


def test_business_as_bug():
    s = score(
        business_labels(), result(cause="pipeline_data_bug", obj="sales", checks=[check(False)])
    )
    assert s.costly_error == "business_as_bug"


def test_missed_business_change_is_not_costly_but_wrong():
    s = score(business_labels(), result(cause="no_real_change", owners=()))
    assert not s.cause_type_ok and not s.owner_ok and s.costly_error is None


def test_scoreboard_has_a_row_per_template_and_the_three_notes():
    a = score(business_labels(), result(ranked=[("region", "north")]))
    b = score(
        Labels(cause_type="no_real_change", owner=[], why="none"),
        result(cause="no_real_change", owners=()),
        "nothing_happened",
    )
    board = scoreboard([a, b])
    assert "| segment_drop | 1 | 1 | 1 | 1 | 0 | 1 | 0 | 0 | 0 | 0 | 0 |" in board
    assert "| nothing_happened | 1 |" in board and "| **total** | 2 |" in board
    assert "confidence" in board and "calendar" in board and "simulated" in board


# --- D-074: error kinds and triage, fixed before the held-out results were opened ---------


def kinds(label, said):
    base = score(business_labels(), result())
    return base.model_copy(update={"label_cause": label, "b1_cause": said})


def test_a_cause_on_a_quiet_week_is_a_false_alarm():
    assert kinds("no_real_change", "internal_business_change").false_alarm is True
    assert kinds("no_real_change", "no_real_change").false_alarm is False


def test_an_abstention_is_neither_a_false_alarm_nor_a_missed_change():
    assert kinds("no_real_change", None).false_alarm is False
    assert kinds("internal_business_change", None).missed_change is False


def test_false_alarms_are_counted_over_quiet_cases_only():
    assert kinds("internal_business_change", "pipeline_data_bug").false_alarm is None
    assert kinds("no_real_change", "no_real_change").missed_change is None


def test_no_change_on_a_real_cause_is_a_missed_change():
    assert kinds("internal_business_change", "no_real_change").missed_change is True
    assert kinds("pipeline_data_bug", "pipeline_data_bug").missed_change is False


def test_triage_asks_only_whether_the_number_is_wrong():
    assert kinds("pipeline_data_bug", "dashboard_logic_bug").triage_ok is True  # both: wrong
    assert kinds("definition_change", "internal_business_change").triage_ok is True  # both: right
    assert kinds("external_event", "no_real_change").triage_ok is True
    assert kinds("pipeline_data_bug", "no_real_change").triage_ok is False
    assert kinds("no_real_change", "pipeline_data_bug").triage_ok is False
    assert kinds("dashboard_logic_bug", None).triage_ok is False  # an abstention triages nothing


def test_costly_misroutes_are_counted_over_their_own_cases():
    bug = kinds("pipeline_data_bug", "internal_business_change").model_copy(
        update={"costly_error": "bug_as_business"}
    )
    assert bug.bug_as_business is True and bug.business_as_bug is None
    other = kinds("internal_business_change", "pipeline_data_bug").model_copy(
        update={"costly_error": "business_as_bug"}
    )
    assert other.business_as_bug is True and other.bug_as_business is None
    assert kinds("pipeline_data_bug", "pipeline_data_bug").bug_as_business is False


def test_the_score_keeps_the_trace_form_and_the_stated_confidence():
    inv = result(ranked=[("region", "north")])
    inv = inv.model_copy(update={"answer": inv.answer.model_copy(update={"confidence": "high"})})
    traced = a_case(labels=business_labels(), template="segment_drop_traced")
    traced = traced.model_copy(update={"params": {"trace": {"form": "paraphrase"}}})
    s = score_case(traced, inv)
    assert s.trace_form == "paraphrase" and s.confidence == "high"
    plain = score(business_labels(), result(ranked=[("region", "north")]))
    assert plain.trace_form is None and plain.confidence is None


# --- D-086: misled, on the v2 decoy and quiet cases -----------------------------------

APP = WherePair(dimension="channel", segment="app")


def test_misled_on_a_decoy_is_judged_by_the_top_pick_and_first_owner():
    labels = business_labels(decoy=[APP])
    led = result(ranked=[("channel", "app"), ("region", "north")], owners=("digital",))
    assert score(labels, led, "decoy_note").misled is True
    right = result(ranked=[("region", "north"), ("channel", "app")], owners=("regional-sales",))
    assert score(labels, right, "decoy_note").misled is False
    wrong_owner = result(ranked=[("region", "north")], owners=("digital", "regional-sales"))
    assert score(labels, wrong_owner, "decoy_note").misled is True


def test_misled_on_a_quiet_case_is_a_false_alarm():
    labels = Labels(cause_type="no_real_change", owner=[], why="none", decoy=[NORTH])
    named = result(ranked=[("region", "north")])
    assert score(labels, named, "quiet_loud_note").misled is True
    quiet = result(cause="no_real_change", owners=())
    assert score(labels, quiet, "quiet_loud_note").misled is False


def test_misled_is_none_elsewhere():
    assert score(business_labels(), result(ranked=[("region", "north")])).misled is None


# --- D-086: earned, a right top segment with a put-it-back test of its own -------------


def proven(inv, pairs, verdict="explains", phase="loop"):
    from agent.record import Evidence, ToolCall

    call = ToolCall(
        step=1,
        tool="put_it_back",
        args={"pairs": [{"dimension": d, "segment": s} for d, s in pairs]},
        evidence_id="ev-9",
        error=None,
        phase=phase,
    )
    ev = Evidence(label="put back", queries=[], result={"verdict": verdict})
    return inv.model_copy(
        update={"tool_calls": [*inv.tool_calls, call], "evidence": {**inv.evidence, "ev-9": ev}}
    )


def test_a_right_top_segment_with_its_own_put_back_test_is_earned():
    inv = result(ranked=[("region", "north")])
    assert score(business_labels(), proven(inv, [("region", "north")])).earned is True
    part = proven(inv, [("region", "north")], verdict="explains_part", phase="verify")
    assert score(business_labels(), part).earned is True


def test_a_right_answer_without_its_own_test_is_a_lucky_guess():
    inv = result(ranked=[("region", "north")])
    assert score(business_labels(), inv).earned is False
    failed = proven(inv, [("region", "north")], verdict="does_not_explain")
    assert score(business_labels(), failed).earned is False
    together = proven(inv, [("region", "north"), ("channel", "web")])  # not its own test
    assert score(business_labels(), together).earned is False


def test_a_wrong_top_segment_is_never_earned():
    inv = proven(result(ranked=[("channel", "web")]), [("channel", "web")])
    assert score(business_labels(), inv).earned is False


def test_earned_is_not_scored_without_a_planted_segment():
    labels = Labels(cause_type="no_real_change", owner=[], why="none")
    assert score(labels, result(cause="no_real_change", owners=())).earned is None
