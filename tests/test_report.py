from datetime import date

from agent.record import (
    Alert,
    Attribution,
    BaselineResult,
    ChangeHit,
    CheckResult,
    Classification,
    Evidence,
    Investigation,
    RankedItem,
    Routing,
)
from agent.report import render_report, save_run

WEEK = date(2018, 5, 21)
EV = Evidence(label="e", queries=["SELECT 1"])


def hand_built(
    change_as="relative", value=1012.0, base=1640.0, change=-0.3829, low=-0.25, high=0.3
):
    return Investigation(
        dataset="olist",
        alert=Alert(metric="orders", week_start=WEEK),
        baseline=BaselineResult(
            status="moved",
            value=value,
            baseline=base,
            change=change,
            change_as=change_as,
            centre=0.01,
            spread=0.09,
            low=low,
            high=high,
            distance=4.4,
            n_history=20,
            evidence=[EV],
        ),
        changes=[
            ChangeHit(
                id="CHG-0042",
                date=date(2018, 5, 15),
                kind="pipeline_deploy",
                object="pipeline:load_orders",
                summary="Tidied the log output",
                team="data-platform",
            )
        ],
        checks=[
            CheckResult(
                check="completeness",
                passed=True,
                table="orders",
                pipeline="load_orders",
                dates=[],
                detail="no day is far below its usual row count",
                evidence=EV,
            )
        ],
        attribution=Attribution(
            ranked=[
                RankedItem(
                    dimension="customer_state", segment="SP", explained_share=0.61, surprise=0.02
                )
            ],
            mechanism=None,
            direction_agrees=True,
            note=None,
            evidence=[EV],
        ),
        classification=Classification(
            cause_type="internal_business_change", object=None, rule="outside_band"
        ),
        routing=Routing(owners=["regional-ops"], reason="concentrated in customer_state = SP"),
    )


def test_report_shows_only_recorded_numbers():
    text = render_report(hand_built())
    assert "1,012" in text and "1,640" in text and "-38.3%" in text
    assert "-25.0%" in text and "+30.0%" in text  # the band
    assert "customer_state = SP" in text and "61.0%" in text
    assert "regional-ops" in text
    assert "simulated" in text.lower()


def test_report_order():
    text = render_report(hand_built())
    order = [
        "Metric: orders",
        "VERDICT",
        "1. Did it move",
        "2. Is the data healthy",
        "3. Where",
        "4. What changed",
        "5. Who",
    ]
    positions = [text.index(word) for word in order]
    assert positions == sorted(positions)


def test_verdict_says_the_number_is_right():
    assert "the number is right and something changed" in render_report(hand_built())


def test_verdict_for_a_data_bug_says_the_number_is_wrong():
    inv = hand_built().model_copy(
        update={
            "classification": Classification(
                cause_type="pipeline_data_bug", object="orders", rule="check_failed"
            )
        }
    )
    assert "the number is wrong" in render_report(inv)


def test_changelog_hits_are_marked_as_simulated_leads():
    text = render_report(hand_built())
    assert "CHG-0042" in text and "possibly related" in text


def test_points_metric_is_printed_in_points():
    inv = hand_built(change_as="points", value=0.19, base=0.056, change=0.134, low=-0.05, high=0.05)
    text = render_report(inv)
    assert "+13.4 points" in text and "19.0%" in text and "5.6%" in text


def test_too_little_history_report():
    inv = hand_built()
    inv = inv.model_copy(
        update={
            "baseline": inv.baseline.model_copy(
                update={"status": "too_little_history", "low": None, "high": None}
            ),
            "classification": Classification(
                cause_type=None, object=None, rule="too_little_history"
            ),
            "attribution": None,
            "routing": Routing(owners=[], reason="too little history"),
        }
    )
    assert "too little history" in render_report(inv).lower()


def test_report_is_plain_ascii():
    # PowerShell output and piped files must not choke on special characters
    render_report(hand_built()).encode("ascii")


def test_saved_run_round_trips(tmp_path):
    inv = hand_built()
    path = tmp_path / "runs" / "one.json"
    save_run(inv, path)
    assert Investigation.model_validate_json(path.read_text()) == inv
