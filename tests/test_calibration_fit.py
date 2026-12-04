"""The fit of the confidence number and its scores (D-092). Plain Python, no model."""

import json
import math

from agent.calibrate import FEATURES, load_calibration
from agent.record import Calibration
from evals.calibration_fit import (
    accuracy_at,
    brier,
    calibration_error,
    choose_l2,
    fit_logistic,
    grouped_folds,
    predict,
    reliability,
)
from scripts import fit_calibration
from tests.test_eval_runner import score


def test_brier_of_certain_right_answers_is_zero_and_of_coin_flips_a_quarter():
    assert brier([1.0, 0.0], [1, 0]) == 0.0 and brier([0.5, 0.5], [1, 0]) == 0.25


def test_calibration_error_is_zero_when_p_matches_the_hit_rate():
    assert calibration_error([0.5] * 10, [1, 0] * 5) == 0.0


def test_calibration_error_of_overconfidence():
    assert abs(calibration_error([0.9] * 10, [1, 0] * 5) - 0.4) < 1e-12


def test_reliability_gives_equal_count_bins_with_the_remainder_last():
    bins = reliability([0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7], [0, 0, 1, 0, 1, 1, 1], bins=3)
    assert [n for _, _, n in bins] == [2, 2, 3]
    assert abs(bins[0][0] - 0.15) < 1e-12 and bins[2][1] == 1.0


def test_the_fit_finds_a_positive_weight_for_a_feature_that_predicts_right():
    X = [[1.0], [1.0], [1.0], [0.0], [0.0], [0.0]]
    y = [1, 1, 0, 0, 0, 1]
    w = fit_logistic(X, y, l2=0.1)
    assert len(w) == 2 and w[1] > 0
    assert predict(w, [1.0]) > predict(w, [0.0])


def test_the_fit_matches_the_hit_rates_with_no_penalty_on_one_binary_feature():
    X = [[1.0]] * 4 + [[0.0]] * 4
    y = [1, 1, 1, 0, 1, 0, 0, 0]
    w = fit_logistic(X, y, l2=1e-9, iters=100)
    assert abs(predict(w, [1.0]) - 0.75) < 1e-4 and abs(predict(w, [0.0]) - 0.25) < 1e-4


def test_a_fold_that_is_all_right_still_gives_finite_weights():  # Review Focus 5
    w = fit_logistic([[1.0], [0.0], [1.0]], [1, 1, 1], l2=1.0)
    assert all(math.isfinite(v) for v in w)


def test_folds_keep_a_cases_runs_together():
    folds = grouped_folds(["a", "a", "a", "b", "b", "c"], k=2)
    assert folds[0] == folds[1] == folds[2] and folds[3] == folds[4]
    assert set(folds) <= {0, 1}


def test_choose_l2_returns_one_out_of_fold_p_per_run():
    X = [[float(i % 2)] for i in range(20)]
    y = [i % 2 for i in range(20)]
    cases = [f"c{i // 2}" for i in range(20)]
    l2, oof = choose_l2(X, y, cases, k=5)
    assert l2 in (0.1, 1.0, 10.0) and len(oof) == 20 and all(0 < p < 1 for p in oof)


def test_accuracy_at_coverage_never_covers_an_abstention():
    assert accuracy_at([0.9, 0.8, None, 0.1], [1, 0, 0, 0], 0.5) == 0.5
    assert accuracy_at([0.9, None, None, None], [1, 0, 0, 0], 0.5) is None


def _folder(tmp_path, name, cases, start):
    """A fake saved eval folder: scores.jsonl and one agent record per run."""
    folder = tmp_path / name
    (folder / "toy").mkdir(parents=True)
    lines = []
    for i, case in enumerate(cases):
        for run in range(3):
            ok = (i + run) % 3 != 0
            s = score(case, run, ok, row="agent").model_copy(
                update={"cause_type_ok": True, "confidence": "high" if ok else "medium"}
            )
            lines.append(s.model_dump_json())
            x = {f: 0.0 for f in FEATURES} | {"own_test": float(ok), "level_high": float(ok)}
            rec = {"calibration": Calibration(features=x, p=None, inconclusive=None).model_dump()}
            (folder / "toy" / f"{case}_agent_r{run}.json").write_text(json.dumps(rec), "utf-8")
    (folder / "scores.jsonl").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return folder


def test_the_fit_script_writes_a_frozen_unshown_file(tmp_path, capsys):
    a = _folder(tmp_path, "a", [f"dev-{i:03d}" for i in range(10)], 0)
    b = _folder(tmp_path, "b", [f"v2s-{i:03d}" for i in range(4)], 10)
    out = tmp_path / "semantic"
    out.mkdir()
    code = fit_calibration.main(
        [
            "--dataset",
            "toy",
            "--runs",
            str(a),
            "--runs",
            str(b),
            "--out-md",
            str(tmp_path / "fit.md"),
            "--write",
            "--folder",
            str(out),
        ]
    )
    assert code == 0
    cal = load_calibration("toy", out)
    assert cal.shown is False and set(cal.coefs) == set(FEATURES)
    assert cal.cases == 14 and cal.runs == 42 and set(cal.level_rates) == {"medium", "high"}
    text = (tmp_path / "fit.md").read_text(encoding="utf-8")
    assert "GATE:" in text and "out-of-fold" in text
    assert capsys.readouterr().out.strip().splitlines()[-1].startswith("GATE:")
