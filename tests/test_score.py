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
