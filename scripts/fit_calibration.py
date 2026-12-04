"""Fit the confidence number on open cases and freeze it (D-092).

    python -m scripts.fit_calibration --dataset olist --runs FOLDER [--runs FOLDER ...]
        --out-md evals/results/calibration_fit_olist.md [--write]

Each FOLDER is a saved eval run: its scores.jsonl and <dataset>/<case>_agent_r<i>.json.
Only the agent row's answered runs are used. The report gives each feature's spread, the
out-of-fold scores of the number and of the three levels, the worst out-of-fold misses
(for the one round of error analysis) and the gate. --write freezes the final fit to
semantic/<dataset>/calibration.yaml with shown: false.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

import yaml

from agent import paths
from agent.calibrate import FEATURES, FILE, Calibrator
from evals.calibration_fit import (
    brier,
    calibration_error,
    choose_l2,
    fit_logistic,
    reliability,
    right,
)
from evals.runner import RunScore

MISSES = 10


def load_runs(folder: Path, dataset: str) -> list[tuple[RunScore, dict[str, float]]]:
    """The agent row's runs that have features, with them."""
    out = []
    for line in (folder / "scores.jsonl").read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        s = RunScore.model_validate(json.loads(line))
        if s.row != "agent" or s.abstained:
            continue
        record = folder / dataset / f"{s.case_id}_agent_r{s.run_index}.json"
        if not record.is_file():
            continue
        cal = json.loads(record.read_text(encoding="utf-8")).get("calibration")
        if cal:
            out.append((s, cal["features"]))
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--dataset", required=True)
    ap.add_argument("--runs", type=Path, action="append", required=True)
    ap.add_argument("--out-md", type=Path, required=True)
    ap.add_argument("--write", action="store_true", help="freeze the fit to calibration.yaml")
    ap.add_argument("--folder", type=Path, help="where to write it (default: semantic/<dataset>)")
    args = ap.parse_args(argv)

    runs = [r for folder in args.runs for r in load_runs(folder, args.dataset)]
    X = [[x[f] for f in FEATURES] for _, x in runs]
    y = [int(right(s)) for s, _ in runs]
    cases = [s.case_id for s, _ in runs]
    levels = [s.confidence for s, _ in runs]

    l2, oof = choose_l2(X, y, cases)
    w = fit_logistic(X, y, l2)
    rates = {
        level: sum(t for t, lv in zip(y, levels, strict=True) if lv == level)
        / max(1, levels.count(level))
        for level in ("medium", "high")
    }
    as_rates = [rates.get(lv, 0.0) for lv in levels]
    b_p, b_levels = brier(oof, y), brier(as_rates, y)

    lines = [
        f"# Calibration fit, {args.dataset} (D-092)",
        "",
        (
            f"Fitted on {', '.join(f.name for f in args.runs)}: {len(set(cases))} cases, "
            f"{len(runs)} answered agent runs, {sum(y)} right."
        ),
        "",
        "| feature | share of runs off its most common value | coefficient |",
        "|---|---|---|",
    ]
    for j, f in enumerate(FEATURES):
        values = [row[j] for row in X]
        mode_count = Counter(values).most_common(1)[0][1]
        lines.append(f"| {f} | {1 - mode_count / len(values):.2f} | {w[j + 1]:+.3f} |")
    lines += [
        f"| (intercept) | | {w[0]:+.3f} |",
        "",
        f"Penalty chosen by 5-fold CV grouped by case: {l2}.",
        "",
        "| | Brier | calibration error |",
        "|---|---|---|",
        f"| the number, out-of-fold | {b_p:.4f} | {calibration_error(oof, y):.4f} |",
        (
            f"| the levels (medium {rates['medium']:.2f}, high {rates['high']:.2f}) "
            f"| {b_levels:.4f} | {calibration_error(as_rates, y):.4f} |"
        ),
        "",
        "Reliability of the out-of-fold number (mean p, share right, runs):",
        "",
        "| mean p | share right | runs |",
        "|---|---|---|",
        *[f"| {mp:.2f} | {hit:.2f} | {n} |" for mp, hit, n in reliability(oof, y)],
        "",
        f"The {MISSES} worst out-of-fold misses:",
        "",
        "| case | run | right | p | features |",
        "|---|---|---|---|---|",
    ]
    worst = sorted(range(len(y)), key=lambda i: -abs(oof[i] - y[i]))[:MISSES]
    for i in worst:
        s, x = runs[i]
        feats = ", ".join(f"{k} {v:g}" for k, v in x.items())
        lines.append(f"| {s.case_id} | {s.run_index} | {y[i]} | {oof[i]:.2f} | {feats} |")
    gate = (
        "GATE: pass"
        if b_p < b_levels
        else f"GATE: stop (p's out-of-fold Brier {b_p:.4f} is not below the levels' {b_levels:.4f})"
    )
    lines += ["", gate]

    args.out_md.parent.mkdir(parents=True, exist_ok=True)
    args.out_md.write_text("\n".join(lines) + "\n", encoding="utf-8")
    if args.write:
        cal = Calibrator(
            intercept=w[0],
            coefs={f: w[j + 1] for j, f in enumerate(FEATURES)},
            l2=l2,
            level_rates=rates,
            shown=False,
            fitted_on=[f.name for f in args.runs],
            cases=len(set(cases)),
            runs=len(runs),
        )
        folder = args.folder or paths.dataset_dir(args.dataset)
        (folder / FILE).write_text(
            "# D-092: fitted on open cases only, then frozen. Never refit on a sealed split.\n"
            + yaml.safe_dump(cal.model_dump(), sort_keys=False),
            encoding="utf-8",
        )
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    sys.exit(main())
