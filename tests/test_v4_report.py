"""The v4 report (D-092): the confidence number's reading, D-087's rule and the quiet
weeks, all written before any v4 case exists."""

from scripts.v4_report import d087_reading, primary, quiet_rates, reading, report
from tests.test_eval_runner import score

RATES = {"medium": 0.5, "high": 0.5}


def test_reading_four_ways():
    assert reading((0.05, 0.01, 0.09), 0.08) == "The number beats the levels."
    assert reading((0.05, 0.01, 0.09), 0.12) == "The number ranks better but is not calibrated."
    assert reading((0.01, -0.02, 0.04), 0.05) == "The number ties the levels."
    assert reading((-0.05, -0.09, -0.01), 0.05) == "The levels beat the number."


def test_the_guard_bar_is_inclusive():
    assert reading((0.05, 0.01, 0.09), 0.10) == "The number beats the levels."


def run(case, i, ok, p, level="high", row="agent", **extra):
    return score(case, i, ok, row=row).model_copy(
        update={"p": p, "confidence": level, "template": "segment_drop"} | extra
    )


def test_primary_is_levels_minus_p_per_case_and_skips_runs_without_a_claim():
    scores = [
        run("c1", 0, True, 1.0),  # levels (0.5-1)^2 = 0.25, p 0
        run("c1", 1, False, 0.0),  # 0.25, 0
        run("c2", 0, True, 0.5),  # 0.25, 0.25
        run("c2", 1, True, None),  # no p: skipped
        run("c3", 0, True, 0.9, abstained=True),  # abstained: skipped
    ]
    mean, low, high = primary(scores, RATES)
    assert abs(mean - 0.125) < 1e-12 and low <= mean <= high


def _lead(case, i, owner_ok, where_ok, template):
    return run(case, i, True, 0.5).model_copy(
        update={
            "owner_ok": owner_ok,
            "where_top1": where_ok,
            "template": template,
            "label_cause": "internal_business_change",
        }
    )


def test_d087_keeps_only_if_gains_cover_losses_and_no_family_loses_two():
    a = [_lead("x1", i, False, False, "note_picks_segment") for i in range(3)]
    a += [_lead("y1", i, True, True, "note_explains") for i in range(2)]
    b = [_lead("x1", i, True, True, "note_picks_segment") for i in range(3)]
    b += [_lead("y1", i, False, True, "note_explains") for i in range(2)]
    verdict, counts = d087_reading(a, b, {})
    assert counts["gained"] == 3 and counts["lost"] == 2
    assert counts["family_lost"] == {"v2: the note explains it": 2}
    assert verdict == "revert D-087"  # a family lost two runs
    verdict, _ = d087_reading(a, b[:4] + a[4:], {})
    assert verdict == "keep D-087"  # 3 gained, 1 lost, no family lost more than one


def test_d087_counts_owner_by_the_reports_top_segment():
    a = [
        _lead("x1", 0, True, True, "note_picks_segment").model_copy(
            update={"b1_where": "region = north", "b1_owners": ["regional-sales"]}
        )
    ]
    b = [a[0].model_copy(update={"b1_owners": ["payments"]})]  # routed to another team
    verdict, counts = d087_reading(a, b, {"region": "regional-sales"})
    assert counts["lost"] == 1 and verdict == "revert D-087"


def test_quiet_rates_count_any_named_cause_as_a_false_alarm():
    quiet = [
        run(f"q{c}", i, True, 0.5).model_copy(
            update={
                "template": "nothing_happened",
                "label_cause": "no_real_change",
                "b1_cause": "internal_business_change" if (c, i) == (0, 0) else "no_real_change",
            }
        )
        for c in range(2)
        for i in range(2)
    ]
    other = [run("s1", 0, True, 0.5)]
    mean, low, high = quiet_rates(quiet + other, "agent")
    assert abs(mean - 0.25) < 1e-12 and low <= mean <= high


def test_the_report_states_the_reading_first_and_every_part():
    a = [run(f"c{c}", i, (c + i) % 3 != 0, 0.2 + 0.1 * c) for c in range(6) for i in range(3)]
    b = [s.model_copy() for s in a]
    text = report(a, b, RATES, {})
    first = text.splitlines()[0]
    assert first.startswith("# v4") and "Reading (D-092):" in text
    for part in (
        "Primary",
        "Guard",
        "Reliability",
        "coverage",
        "Quiet weeks",
        "D-087",
        "arm B",
        "inconclusive",
    ):
        assert part in text, part


def test_the_report_states_no_spend_from_scores():
    """A score's usd counts a replayed reply at what it first cost, so a sum of them is
    not what a run spent (the eval log's "Total spent" is); found on the v4 report."""
    a = [run("c1", i, True, 0.6).model_copy(update={"usd": 0.5}) for i in range(3)]
    assert "Spent" not in report(a, a, RATES, {})


def test_level_rates_come_from_the_committed_frozen_copy():  # final review I1
    """D-092 removes calibration.yaml when the number is not shown; the report re-runs with
    the exact rates frozen at v4-freeze, from a copy committed with the results (a fresh
    clone or CI has no tag)."""
    from scripts.v4_report import FROZEN, frozen_rates

    assert FROZEN.name == "v4_frozen_calibration.yaml" and FROZEN.is_file()
    rates = frozen_rates()
    assert set(rates) == {"medium", "high"} and abs(rates["medium"] - 4 / 11) < 1e-12


def test_each_arm_states_where_and_owner_both_ways():  # final review I2
    a = [
        _lead("x1", 0, True, True, "note_picks_segment").model_copy(
            update={"b1_where": "region = north", "b1_owners": ["payments"]}
        ),
        _lead("x2", 0, True, False, "note_picks_segment"),
    ]
    text = report(a, a, RATES, {"region": "regional-sales"})
    assert "| arm A | 0.50 | 1.00 | 0.50 |" in text  # where, owner as scored, by top segment
    assert "| arm B | 0.50 | 1.00 | 0.50 |" in text
