from datetime import date

import pytest
import yaml

from agent.record import Alert
from evals.cli import main as evals_main
from evals.generate import (
    MAX_REDRAWS,
    GenerationError,
    Workspace,
    case_key,
    eligible_weeks,
    generate_cases,
    split_cases,
)
from evals.recipes import ExcludedWindow, Labels, load_eval_config, save_case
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
        config_src=TOY_DIR,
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


# --- D-073: the held-out set, generated once at the freeze ---------------------------


def split_ws(toy_config, toy_db, tmp_path, split, seed, count):
    ws = workspace(toy_config, toy_db, tmp_path)
    plan = [{"template": "stub", "count": count}]
    ws.eval_config = EVAL.model_copy(update={f"{split}_seed": seed, f"{split}_plan": plan})
    return ws


def heldout_ws(toy_config, toy_db, tmp_path, count):
    return split_ws(toy_config, toy_db, tmp_path, "heldout", 9, count)


def test_heldout_never_copies_a_dev_case(toy_config, toy_db, tmp_path):
    ws = heldout_ws(toy_config, toy_db, tmp_path, 6)
    weeks = eligible_weeks(ws, "sales")
    dev = {case_key("stub", Alert(metric="sales", week_start=w), {}) for w in weeks[::2]}
    cases = split_cases("heldout", ws, dev, {"stub": stub(0)})
    assert [c.id for c in cases] == [f"heldout-00{i}" for i in range(1, 7)]
    assert all(c.split == "heldout" and c.seed.startswith("9:heldout:") for c in cases)
    assert not {case_key(c.template, c.alert, c.params) for c in cases} & dev
    assert any(c.redraws for c in cases)  # some draws did land on a dev case


def test_heldout_may_share_a_week_with_another_template(toy_config, toy_db, tmp_path):
    """F-022: dev uses nearly every eligible Olist week, so only exact copies are avoided."""
    ws = heldout_ws(toy_config, toy_db, tmp_path, 3)
    dev = {
        case_key("other", Alert(metric="sales", week_start=w), {})
        for w in eligible_weeks(ws, "sales")
    }
    cases = split_cases("heldout", ws, dev, {"stub": stub(0)})
    assert [c.redraws for c in cases] == [0, 0, 0]


def test_a_copy_means_the_same_planted_change():
    """F-022: dev has three different mix shifts on one week; only identical draws are copies."""
    a = Alert(metric="late_rate", week_start=date(2017, 11, 6))
    shift = {"dimension": "payment_type", "segments": ["credit_card"], "fraction": 0.85}
    assert case_key("mix_shift", a, shift) == case_key("mix_shift", a, dict(shift))
    assert case_key("mix_shift", a, shift) != case_key("mix_shift", a, {**shift, "fraction": 0.7})
    assert case_key("nothing_happened", a, {}) != case_key("mix_shift", a, {})


def test_heldout_needs_its_own_seed_and_plan(toy_config, toy_db, tmp_path):
    with pytest.raises(GenerationError, match="heldout_seed"):
        split_cases("heldout", workspace(toy_config, toy_db, tmp_path), set(), {"stub": stub(0)})


@pytest.mark.parametrize("split", ["heldout", "transfer", "v2"])
def test_a_sealed_split_is_generated_only_once(split, capsys, monkeypatch, tmp_path):
    folder = tmp_path / "evals" / "cases" / split
    folder.mkdir(parents=True)
    (folder / f"{split}-001.yaml").write_text("sealed", encoding="utf-8")
    monkeypatch.setattr("evals.cli.paths.repo_root", lambda: tmp_path)
    assert evals_main(["generate", "--dataset", "olist", "--split", split]) == 2
    assert "already" in capsys.readouterr().err
    assert [p.name for p in folder.iterdir()] == [f"{split}-001.yaml"]  # nothing written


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


# --- final review, finding 3: materiality a detector could see; controls not chosen by B1 --


from evals.generate import is_material


def test_material_means_moved_against_its_own_baseline():
    # dev-001 before the fix: the planted segment fell 52%, but the week was only 2.9% off its baseline
    assert not is_material(before=1000, after=870, observed=-0.029)
    assert is_material(before=1000, after=870, observed=-0.13)
    assert not is_material(before=1000, after=960, observed=-0.20)  # planted effect too small
    assert not is_material(before=1000, after=870, observed=None)


def test_eligible_weeks_do_not_ask_the_band(toy_config, toy_db, tmp_path):
    from agent.baseline import judge_week
    from agent.context import open_context
    from agent.metrics import weekly_series
    from evals.templates.base import simple_weeks

    ws = workspace(toy_config, toy_db, tmp_path)
    metric = toy_config.metrics["late_share"]
    with open_context(toy_db, toy_config, tmp_path) as ctx:
        series, _ = weekly_series(ctx.con, metric, toy_config.data_start, toy_config.data_end)
    values = {w: v.value for w, v in series.items()}
    expected = []
    for week in simple_weeks(toy_config, EVAL):
        r = judge_week(values, week, metric.change_as, toy_config.data_start)
        relative = (r.value - r.baseline) / r.baseline
        if abs(relative) < 0.10:
            expected.append(week)
    assert eligible_weeks(ws, "late_share") == expected


@pytest.mark.parametrize("split", ["heldout", "shakeout", "transfer", "v2_shakeout", "v2"])
def test_the_eval_runs_on_every_split(split, capsys, monkeypatch, tmp_path):
    """D-073, D-076: the sealed runs and the shake-out use the same eval command as dev."""
    (tmp_path / "evals" / "cases" / split).mkdir(parents=True)
    monkeypatch.setattr("evals.cli.paths.repo_root", lambda: tmp_path)
    args = ["eval", "--dataset", "olist", "--split", split, "--rows", "b1plus"]
    assert evals_main([*args, "--max-usd", "0", "--crash-only"]) == 2
    assert "no olist cases in" in capsys.readouterr().err


# --- D-076: the shake-out and transfer splits ------------------------------------------


def test_a_split_reads_its_own_seed_and_plan(toy_config, toy_db, tmp_path):
    ws = split_ws(toy_config, toy_db, tmp_path, "transfer", 5, 2)
    cases = split_cases("transfer", ws, set(), {"stub": stub(0)})
    assert [c.id for c in cases] == ["transfer-001", "transfer-002"]
    assert all(c.split == "transfer" and c.seed.startswith("5:transfer:") for c in cases)


def test_a_split_with_no_seed_or_plan_is_refused(toy_config, toy_db, tmp_path):
    with pytest.raises(GenerationError, match="shakeout_seed"):
        split_cases("shakeout", workspace(toy_config, toy_db, tmp_path), set(), {"stub": stub(0)})


def test_only_held_out_transfer_and_v2_are_sealed(tmp_path):
    from evals.cli import already_sealed

    for split in ("heldout", "transfer", "v2", "shakeout", "v2_shakeout", "dev"):
        (tmp_path / split).mkdir()
        (tmp_path / split / f"{split}-001.yaml").write_text("x", encoding="utf-8")
    assert already_sealed("heldout", tmp_path) and already_sealed("transfer", tmp_path)
    assert already_sealed("v2", tmp_path)  # D-086
    assert not already_sealed("shakeout", tmp_path) and not already_sealed("dev", tmp_path)
    assert not already_sealed("v2_shakeout", tmp_path)
    (tmp_path / "transfer" / "transfer-001.yaml").unlink()
    assert not already_sealed("transfer", tmp_path)  # an empty sealed folder may be filled


def test_a_sealed_split_avoids_every_open_case_of_its_dataset(tmp_path):
    """Final review, issue 4: the transfer set must avoid the shake-out's cases too."""
    from evals.cli import open_case_keys
    from tests.test_recipes import a_case

    for split in ("dev", "shakeout", "v2_shakeout"):
        folder = tmp_path / split
        folder.mkdir()
        case = a_case(split=split, id=f"{split}-001")
        save_case(case, folder / f"{case.id}.yaml")
    other = a_case(split="dev", id="dev-002", dataset="elsewhere")
    save_case(other, tmp_path / "dev" / "dev-002.yaml")
    sealed = tmp_path / "transfer"
    sealed.mkdir()
    save_case(a_case(split="transfer", id="transfer-001"), sealed / "transfer-001.yaml")
    keys = open_case_keys(tmp_path, "toy")
    assert len(keys) == 1  # the open cases share a key; the other dataset's is out
    assert open_case_keys(tmp_path, "elsewhere") and open_case_keys(tmp_path, "none") == set()


# --- D-086: the v2 splits -------------------------------------------------------------


def test_the_v2_split_reads_its_own_seed_and_plan(toy_config, toy_db, tmp_path):
    ws = split_ws(toy_config, toy_db, tmp_path, "v2", 11, 2)
    cases = split_cases("v2", ws, set(), {"stub": stub(0)})
    assert [c.id for c in cases] == ["v2-001", "v2-002"]
    assert all(c.split == "v2" and c.seed.startswith("11:v2:") for c in cases)


def test_the_olist_v2_seeds_and_plans_are_written_down():
    from agent import paths

    eval_config = load_eval_config(paths.repo_root() / "evals" / "datasets" / "olist.yaml")
    shake = {p["template"]: p["count"] for p in eval_config.v2_shakeout_plan}
    sealed = {p["template"]: p["count"] for p in eval_config.v2_plan}
    assert shake == {
        "note_picks_segment": 8,
        "note_explains": 1,
        "decoy_note": 1,
        "quiet_loud_note": 1,
    }
    assert sealed == {
        "note_picks_segment": 16,
        "note_explains": 10,
        "decoy_note": 8,
        "quiet_loud_note": 6,
    }
    seeds = {
        eval_config.dev_seed,
        eval_config.heldout_seed,
        eval_config.v2_shakeout_seed,
        eval_config.v2_seed,
    }
    assert None not in seeds and len(seeds) == 4  # never a held-out seed again


# --- D-092: one key per quiet week, and the v4 splits ------------------------------------


def test_two_quiet_templates_on_one_metric_week_are_the_same_case():
    alert = Alert(metric="sales", week_start=WEEK25)
    a = case_key("nothing_happened", alert, {})
    b = case_key("quiet_loud_note", alert, {"note": {"summary": "big launch"}})
    c = case_key("quiet_week", alert, {"note": {"summary": "other"}})
    assert a == b == c == ("quiet", "sales", WEEK25, "")


def test_other_templates_keep_their_params_in_the_key():
    alert = Alert(metric="sales", week_start=WEEK25)
    assert case_key("segment_drop", alert, {"x": 1}) != case_key("segment_drop", alert, {"x": 2})


def test_v4_is_sealed_and_v4_shakeout_is_open():
    from evals.cli import SPLITS
    from evals.generate import SEALED

    assert "v4" in SEALED and "v4_shakeout" not in SEALED
    assert {"v4", "v4_shakeout"} <= set(SPLITS)
