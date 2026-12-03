"""The airline replay's scored tables (D-082, plan task 10): every number in
docs/REPLAY_REPORT.md comes from this script, which reads only the saved run.

    uv run python -m scripts.replay_report --run r002

Each alert day's saved record is scored against the expected answers written into D-082
before any full run (the same answers are listed below as data). A day the expected table
calls quiet that raised an alert is a false alarm.
"""

from __future__ import annotations

import argparse
import json
from datetime import date, timedelta

from agent import paths

OPS, WN_DESK, PIPE = "operations-desk", "wn-desk", "data-pipeline"
STORM = ("external_event", None, OPS)
WN = ("internal_business_change", "WN", WN_DESK)


def _days(first: str, last: str) -> list[str]:
    a, b = date.fromisoformat(first), date.fromisoformat(last)
    return [(a + timedelta(days=i)).isoformat() for i in range((b - a).days + 1)]


EXPECTED: dict[tuple[str, str], tuple[str, str | None, str]] = {
    ("flights", "2022-12-13"): ("pipeline_data_bug", None, PIPE),
    **{("cancellation_rate", d): STORM for d in _days("2022-12-22", "2022-12-26")},
    **{("cancellation_rate", d): WN for d in _days("2022-12-27", "2022-12-29")},
    **{("late_arrival_rate", d): STORM for d in _days("2022-12-21", "2022-12-24")},
    ("late_arrival_rate", "2023-01-03"): WN,
    ("flights", "2022-12-25"): STORM,
    ("flights", "2023-01-01"): STORM,
    **{
        ("flights", d): WN
        for d in ["2022-12-02", "2022-12-16", "2022-12-21", "2022-12-23", "2022-12-24"]
    },
}
NOT_SCORED = {
    ("flights", "2022-12-20"),
    ("flights", "2023-01-05"),
    ("flights", "2023-01-06"),
    ("cancellation_rate", "2023-01-04"),
    ("late_arrival_rate", "2023-01-04"),
}


def score(answer: dict, expected: tuple[str, str | None, str]) -> bool:
    cause, airline, owner = expected
    pairs = {(p["dimension"], p["segment"]) for p in answer["pairs"]}
    return (
        answer["cause_type"] == cause
        and (airline is None or ("airline", airline) in pairs)
        and bool(answer["owners"])
        and answer["owners"][0] == owner
    )


def _named(answer: dict) -> str:
    pairs = ", ".join(f"{p['dimension']} {p['segment']}" for p in answer["pairs"][:2])
    cause = (answer["cause_type"] or "abstain").replace("_", " ")
    owner = answer["owners"][0] if answer["owners"] else "nobody"
    return f"{cause}{f' ({pairs})' if pairs else ''} → {owner}"


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m scripts.replay_report")
    parser.add_argument("--run", required=True)
    args = parser.parse_args()
    out = paths.data_dir() / "runs" / "replay" / args.run
    lines = [json.loads(x) for x in (out / "days.jsonl").read_text(encoding="utf-8").splitlines()]
    run = json.loads((out / "run.json").read_text(encoding="utf-8"))

    rows, tally = [], {"right": 0, "wrong": 0, "not scored": 0, "false alarm": 0}
    paid_tally = {"right": 0, "wrong": 0, "not scored": 0, "false alarm": 0}
    for d in lines:
        for a in d["actions"]:
            if a["reason"] == "quiet day":
                continue
            record = json.loads((out / a["record"]).read_text(encoding="utf-8"))
            answer = record["investigation"]["answer"]
            key = (a["metric"], d["day"])
            if key in EXPECTED:
                verdict = "right" if score(answer, EXPECTED[key]) else "wrong"
            elif key in NOT_SCORED:
                verdict = "not scored"
            else:
                verdict = "false alarm"
            tally[verdict] += 1
            if a["action"] == "investigation":
                paid_tally[verdict] += 1
            kind = "paid" if a["action"] == "investigation" else "statistics"
            rows.append(
                f"| {d['day']} | {a['metric']} | {kind} | {a['reason']} | {_named(answer)} | "
                f"{verdict} | ${a['usd']:.4f} | {a['seconds']:.1f} s |"
            )
    missed = [
        f"{m} {day}"
        for (m, day) in EXPECTED
        if not any(d["day"] == day and d["metrics"][m]["status"] == "moved" for d in lines)
    ]
    paid = [a for d in lines for a in d["actions"] if a["action"] == "investigation"]
    totals = run["totals"]
    print(
        f"Run {args.run}: {totals['days']} days, {totals['investigations']} paid investigations, "
        f"${totals['usd']:.4f}, {totals['model_calls']} model calls, {totals['seconds']:.0f} s."
    )
    if paid:
        print(
            f"Per paid investigation: ${sum(a['usd'] for a in paid) / len(paid):.4f} and "
            f"{sum(a['seconds'] for a in paid) / len(paid):.1f} s on average."
        )
    print(f"Every alert day's answer: {tally}")
    print(f"Paid investigations only: {paid_tally}")
    print(f"Expected alerts that never fired: {', '.join(missed) or 'none'}")
    print()
    print("| day | metric | run | why | answer → first owner | verdict | cost | time |")
    print("|---|---|---|---|---|---|---|---|")
    print("\n".join(rows))


if __name__ == "__main__":
    main()
