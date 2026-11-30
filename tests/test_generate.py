from datetime import date

import pytest
import yaml

from agent.record import Alert
from evals.cli import main as evals_main
from evals.generate import MAX_REDRAWS, GenerationError, Workspace, eligible_weeks, generate_cases
from evals.recipes import ExcludedWindow, Labels, load_eval_config
from evals.templates import TEMPLATES
from evals.templates.base import Applied, Template
from tests.toy import TOY_DIR, WEEK25

EVAL = load_eval_config(TOY_DIR / "eval.yaml")
OWNERS = yaml.safe_load((TOY_DIR / "context" / "owners.yaml").read_text())
PLAN = [("segment_drop", 2), ("missing_day", 1), ("nothing_happened", 1)]


def workspace(toy_config, toy_db, tmp_path, eval_config=EVAL):
    return Workspace(
        config=toy_config,
        eval_config=eval_config,
        owners=OWNERS,
        base_db=toy_db,
        context_src=TOY_DIR / "context",
        out_root=tmp_path / "built",
    )


def summary(cases):
    return [(c.id, c.template, c.alert, c.params, c.labels) for c in cases]


def test_same_seed_same_cases(toy_config, toy_db, tmp_path):
    a = generate_cases("dev", 7, PLAN, workspace(toy_config, toy_db, tmp_path / "a"))
    b = generate_cases("dev", 7, PLAN, workspace(toy_config, toy_db, tmp_path / "b"))
    assert summary(a) == summary(b)
    assert [c.id for c in a] == ["dev-001", "dev-002", "dev-003", "dev-004"]
    assert [c.template for c in a] == [
        "segment_drop",
        "segment_drop",
        "missing_day",
        "nothing_happened",
    ]


def test_different_seed_different_cases(toy_config, toy_db, tmp_path):
    a = generate_cases("dev", 7, PLAN, workspace(toy_config, toy_db, tmp_path / "a"))
    b = generate_cases("dev", 8, PLAN, workspace(toy_config, toy_db, tmp_path / "b"))
    assert summary(a) != summary(b)


def test_every_generated_case_passed_its_self_check(toy_config, toy_db, tmp_path):
    for case in generate_cases("dev", 7, PLAN, workspace(toy_config, toy_db, tmp_path)):
        assert case.seed.startswith("7:dev:")
        assert case.labels.cause_type in {
            "internal_business_change",
            "pipeline_data_bug",
            "no_real_change",
        }


def test_excluded_weeks_are_never_drawn(toy_config, toy_db, tmp_path):
    # exclude every week except two
    window = ExcludedWindow(start=date(2024, 1, 1), end=date(2024, 6, 16), reason="test")
    late = ExcludedWindow(start=date(2024, 7, 1), end=date(2024, 7, 28), reason="test")
    ev = EVAL.model_copy(update={"exclude_weeks": [window, late]})
    cases = generate_cases("dev", 3, PLAN, workspace(toy_config, toy_db, tmp_path, ev))
    assert {c.alert.week_start for c in cases} <= {date(2024, 6, 17), WEEK25}


def test_weeks_without_history_are_never_drawn(toy_config, toy_db, tmp_path):
    weeks = eligible_weeks(workspace(toy_config, toy_db, tmp_path), "sales")
    assert weeks and min(weeks) >= date(2024, 4, 22)


def test_eligible_weeks_are_quiet_on_the_base_data(toy_config, toy_db, tmp_path):
    ws = workspace(toy_config, toy_db, tmp_path)
    late = eligible_weeks(ws, "late_share")
    sales = eligible_weeks(ws, "sales")
    assert len(late) == len(sales) - 1  # the toy late share has one flagged week (Task 11)


def stub(fail_times):
    calls = {"n": 0}

    def draw(env):
        return Alert(metric="sales", week_start=env.rng.choice(env.weeks("sales"))), {}

    def apply(con, alert, params, env):
        return Applied(labels=Labels(cause_type="no_real_change", owner=[], why="none"))

    def verify(case_con, base_con, alert, params, env):
        calls["n"] += 1
        return calls["n"] > fail_times

    return Template("stub", None, draw, apply, verify)


def test_failed_self_check_redraws_and_records_it(toy_config, toy_db, tmp_path):
    cases = generate_cases(
        "dev", 1, [("stub", 1)], workspace(toy_config, toy_db, tmp_path), {"stub": stub(2)}
    )
    assert cases[0].redraws == 2 and cases[0].seed == "1:dev:1:2"


def test_gives_up_after_max_redraws(toy_config, toy_db, tmp_path):
    ws = workspace(toy_config, toy_db, tmp_path)
    with pytest.raises(GenerationError, match="stub"):
        generate_cases("dev", 1, [("stub", 1)], ws, {"stub": stub(MAX_REDRAWS + 5)})


def test_failed_draws_leave_no_build_behind(toy_config, toy_db, tmp_path):
    ws = workspace(toy_config, toy_db, tmp_path)
    generate_cases("dev", 1, [("stub", 1)], ws, {"stub": stub(2)})
    builds = [p for p in ws.out_root.iterdir() if p.is_dir() and p.name != "_base"]
    assert len(builds) == 1  # the kept draw; "_base" holds the untouched data's context


def test_heldout_is_refused(capsys):
    assert evals_main(["generate", "--dataset", "olist", "--split", "heldout"]) == 2
    assert "week-4 freeze" in capsys.readouterr().err


def test_templates_used_by_the_plan_exist():
    assert {name for name, _ in PLAN} <= set(TEMPLATES)


def test_an_immaterial_business_change_never_becomes_a_case(toy_config, toy_db, tmp_path):
    """D-025: a planted business change must move the week's total at least 10%."""
    lazy = stub(0)
    lazy = Template("lazy", "material", lazy.draw, lazy.apply, lazy.verify)  # changes nothing
    with pytest.raises(GenerationError, match="lazy"):
        generate_cases(
            "dev", 1, [("lazy", 1)], workspace(toy_config, toy_db, tmp_path), {"lazy": lazy}
        )


def test_a_material_drop_does_not_need_the_band_to_notice(toy_config, toy_db, tmp_path):
    # Every generated segment drop moved its week's total at least 10%, band or no band.
    cases = generate_cases("dev", 7, [("segment_drop", 3)], workspace(toy_config, toy_db, tmp_path))
    assert all(c.params["fraction"] >= 0.3 for c in cases)
