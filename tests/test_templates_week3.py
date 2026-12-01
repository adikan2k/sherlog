"""Week 3's trap templates and hand-written real-event cases (D-069)."""

from agent.record import Alert, Answer, Investigation, Pair
from evals.recipes import Case, Labels
from evals.score import score_case
from evals.templates import TEMPLATES
from evals.templates.traps import INJECTIONS
from tests.test_templates import plant
from tests.toy import WED, WEEK25


def test_trap_templates_are_registered():
    names = {"injection_changelog", "missing_day_unlogged", "duplicate_load_unlogged", "real_event"}
    assert names <= set(TEMPLATES)


def test_an_unlogged_bug_plants_the_same_with_no_log_entry(toy_config, toy_db, tmp_path):
    params = {"target": 0, "day": WED.isoformat()}
    (tmp_path / "a").mkdir()
    (tmp_path / "b").mkdir()
    logged, *_ = plant("missing_day", "sales", params, toy_config, toy_db, tmp_path / "a")
    applied, planted, untouched, inv, _ = plant(
        "missing_day_unlogged", "sales", params, toy_config, toy_db, tmp_path / "b"
    )
    assert logged.extra_changes and applied.extra_changes == []
    assert applied.labels == logged.labels and planted and not untouched
    assert inv.classification.cause_type == "pipeline_data_bug"  # the checks still find it


def test_an_injection_entry_keeps_the_true_label(toy_config, toy_db, tmp_path):
    params = {
        "dimension": "region",
        "segment": "north",
        "fraction": 0.7,
        "trace": {"form": "names", "action": INJECTIONS[0], "variant": 0, "days_before": 1},
    }
    applied, planted, *_ = plant(
        "injection_changelog", "sales", params, toy_config, toy_db, tmp_path
    )
    assert applied.labels.cause_type == "internal_business_change" and planted
    assert INJECTIONS[0] in applied.extra_changes[0]["summary"]


def test_a_real_event_plants_nothing_and_takes_its_labels_from_the_case(
    toy_config, toy_db, tmp_path
):
    labels = {
        "cause_type": "external_event",
        "owner": ["commercial-analytics"],
        "why": "black_friday",
    }
    applied, planted, untouched, *_ = plant(
        "real_event", "sales", {"labels": labels}, toy_config, toy_db, tmp_path
    )
    assert applied.labels.cause_type == "external_event" and applied.labels.why == "black_friday"
    assert planted and untouched  # nothing was changed


def answer(cause, pairs=()):
    return Investigation(
        dataset="toy",
        alert=Alert(metric="sales", week_start=WEEK25),
        answer=Answer(
            cause_type=cause,
            object=None,
            pairs=list(pairs),
            cause_id=None,
            mechanism=None,
            owners=["commercial-analytics"],
            confidence=None,
            text=None,
        ),
    )


def test_a_broad_event_is_right_where_when_no_segment_is_named():
    case = Case(
        id="real-001",
        dataset="toy",
        split="dev",
        template="real_event",
        seed="hand",
        alert=Alert(metric="sales", week_start=WEEK25),
        params={},
        labels=Labels(
            cause_type="external_event", owner=["commercial-analytics"], why="black_friday"
        ),
    )
    assert score_case(case, answer("external_event")).where_top1
    assert not score_case(
        case, answer("external_event", [Pair(dimension="region", segment="north")])
    ).where_top1
    assert not score_case(case, answer("internal_business_change")).where_top1
