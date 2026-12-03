"""The airline replay's expected answers (D-082, plan task 10, spec 5.10): a fixed rule,
written before any full replay, that sets no threshold.

For each day of the replay window and each metric: the value and its band status with the
calibrated band, and the same with Southwest's flights (airline WN) taken out of the day
and of its history. Each alert day gets one label:

    Southwest alone   outside the band with Southwest, inside it without
    broad             outside the band both ways
    quiet             inside the band (any alert here is a false alarm)

It reads the whole archive (December 2022 and January 2023 included) into a scratch
database under the data folder, and writes evals/results/airline_expected.md.

    uv run python -m scripts.airline_expected
"""

from __future__ import annotations

import dataclasses
from datetime import date, timedelta

from agent import paths
from agent.baseline import baseline_stage
from agent.config import load_config
from agent.context import open_context
from agent.record import Alert, BaselineResult, Investigation
from scripts.replay_base import build_base

DATASET = "airline"
FIRST, LAST = date(2022, 12, 1), date(2023, 1, 10)
WITHOUT = "airline <> 'WN'"


def label(full: BaselineResult, without: BaselineResult) -> str:
    if full.status != "moved":
        return "quiet"
    return "Southwest alone" if without.status != "moved" else "broad"


def _value(x: float | None, change_as: str) -> str:
    if x is None:
        return "n/a"
    return f"{x:.2%}" if change_as == "points" else f"{x:,.0f}"


def main() -> None:
    config = load_config(paths.dataset_dir(DATASET))
    work = paths.data_dir() / DATASET / "expected"
    db = work / "all.duckdb"
    work.mkdir(parents=True, exist_ok=True)
    build_base(config, paths.data_dir() / "archive" / DATASET, work / "landing", db, LAST)
    context = paths.data_dir() / DATASET / "base" / "context"  # its calendar, for the band
    without = config.model_copy(
        update={
            "metrics": {
                name: m.model_copy(
                    update={"filter": f"({m.filter}) AND {WITHOUT}" if m.filter else WITHOUT}
                )
                for name, m in config.metrics.items()
            }
        }
    )
    rows = []
    with open_context(db, config, context) as ctx:
        ctx_without = dataclasses.replace(ctx, config=without)
        day = FIRST
        while day <= LAST:
            for name, metric in config.metrics.items():
                inv = Investigation(dataset=DATASET, alert=Alert(metric=name, week_start=day))
                full = baseline_stage(inv, ctx).baseline
                wn_out = baseline_stage(inv, ctx_without).baseline
                rows.append(
                    f"| {day} | {day:%a} | {name} | {_value(full.value, metric.change_as)} | "
                    f"{full.status} | {_value(wn_out.value, metric.change_as)} | "
                    f"{wn_out.status} | {label(full, wn_out)} |"
                )
            day += timedelta(days=1)
    head = (
        "# The airline replay's expected labels\n\n"
        "Written by `scripts/airline_expected.py` before any full replay (D-082). Each day is\n"
        "judged with the calibrated band (thresholds from January to November 2022 only),\n"
        "once with every airline and once with Southwest (WN) taken out of the day and its\n"
        "history. A fixed rule; it sets no threshold.\n\n"
        "| day | weekday | metric | value | status | value without WN | status without WN | label |\n"
        "|---|---|---|---|---|---|---|---|\n"
    )
    out = paths.repo_root() / "evals" / "results" / "airline_expected.md"
    out.write_text(head + "\n".join(rows) + "\n", encoding="utf-8")
    print(f"written to {out}")


if __name__ == "__main__":
    main()
