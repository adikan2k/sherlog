"""Write the airline page's data file (D-084): site/data/airline.json, from one saved replay
run and nothing else. Every number and every line of text the page shows is written here by
code; the page only formats.

    uv run python -m scripts.export_airline_data --run r002 [--statistics-run r004]

Verdicts use the expected answers written into D-082 before any full run
(`scripts.replay_report`), the same rules as docs/REPLAY_REPORT.md.
"""

from __future__ import annotations

import argparse
import json
from datetime import date
from pathlib import Path

from agent import paths
from agent.config import DatasetConfig, load_config
from replay.changed import changed_text
from scripts.export_site_data import agreement_kind
from scripts.replay_report import EXPECTED, NOT_SCORED, score

DATASET = "airline"
LABELS = {
    "flights": "Flights",
    "cancellation_rate": "Cancellation rate",
    "late_arrival_rate": "Late-arrival rate",
}
# The four days worth opening, chosen from D-082's expected answers before the run.
STORIES = [
    (
        "2022-12-13",
        "flights",
        "A data bug",
        "Planted: the day was loaded twice, and the load log said success.",
    ),
    (
        "2022-12-22",
        "cancellation_rate",
        "The storm",
        "Every airline at once, inside the storm's dates.",
    ),
    (
        "2022-12-27",
        "cancellation_rate",
        "Southwest alone",
        "Putting Southwest back brings the rate back to normal.",
    ),
    (
        "2023-01-10",
        "flights",
        "A false alarm",
        "A knock-on of the planted bug: the doubled day stayed in the history.",
    ),
]


def _lines(path: Path) -> list[dict]:
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x]


def band_values(m: dict, change_as: str) -> tuple[float | None, float | None]:
    """The day's normal band in the metric's own units: the band is learned on the change
    from the usual level, so it is moved back onto that level."""
    value, change, low, high = m["value"], m["change"], m["low"], m["high"]
    if None in (value, change, low, high):
        return None, None
    if change_as == "points":
        usual = value - change
        return usual + low, usual + high
    usual = value / (1 + change) if change != -1 else None
    if usual is None:
        return None, None
    return usual * (1 + low), usual * (1 + high)


def _fmt(x: float | None, change_as: str) -> str:
    if x is None:
        return "n/a"
    return f"{x:.1%}" if change_as == "points" else f"{x:,.0f}"


def _cause(c: str | None) -> str:
    return c.replace("_", " ") if c else "no answer (abstained)"


def verdict(metric: str, day: str, answer: dict) -> tuple[str, str | None]:
    """Right, wrong, not scored or false alarm, and what was expected (D-082)."""
    key = (metric, day)
    if key in EXPECTED:
        cause, airline, owner = EXPECTED[key]
        expected = f"{_cause(cause)}{f' (airline {airline})' if airline else ''} → {owner}"
        return ("right" if score(answer, EXPECTED[key]) else "wrong"), expected
    if key in NOT_SCORED:
        return "not scored", None
    return "false alarm", None


def _action(run_dir: Path, a: dict) -> dict:
    record = json.loads((run_dir / a["record"]).read_text(encoding="utf-8"))
    inv = record["investigation"]
    answer = inv["answer"]
    quiet = a["reason"] == "quiet day"
    v, expected = (
        (None, None) if quiet else verdict(a["metric"], inv["alert"]["week_start"], answer)
    )
    adj = inv.get("adjudication") or {}
    return {
        "metric": a["metric"],
        "incident": a["incident"],
        "kind": "paid" if a["action"] == "investigation" else "statistics",
        "reason": a["reason"],
        "status": record["status"],
        "cause": _cause(answer["cause_type"]),
        "abstained": answer["cause_type"] is None,
        "pairs": [f"{p['dimension']} {p['segment']}" for p in answer["pairs"]],
        "owner": answer["owners"][0] if answer["owners"] else None,
        "verdict": v,
        "expected": expected,
        "draft": record["draft"],
        "what_changed": changed_text(record["what_changed"]) if record["what_changed"] else None,
        "tool_calls": len(inv["tool_calls"]),
        "validity": adj.get("validity"),
        "usd": a["usd"],
        "seconds": a["seconds"],
    }


def _log(d: dict, actions: list[dict], config: DatasetConfig) -> list[str]:
    fault = " · planted: loaded twice (simulated)" if d["fault"] == "double" else ""
    out = [f"loaded {d['rows_loaded']:,} flights · load log: {d['load_status']}{fault}"]
    for name, m in d["metrics"].items():
        state = {
            "moved": "outside its normal range",
            "no_real_change": "inside its normal range",
        }.get(m["status"], "too little history")
        out.append(
            f"{LABELS.get(name, name)} {_fmt(m['value'], config.metrics[name].change_as)} · {state}"
        )
    for i in d["incidents"]:
        out.append(f"incident {i['id']} ({LABELS.get(i['metric'], i['metric'])}) {i['state']}")
    for a in actions:
        label = LABELS.get(a["metric"], a["metric"])
        if a["kind"] == "paid":
            valid = (
                f" · cited queries re-run: {a['validity']:.0%}" if a["validity"] is not None else ""
            )
            out.append(f"{label}: paid investigation ({a['reason']})")
            out.append(
                f"{a['tool_calls']} tool calls{valid} · ${a['usd']:.4f} · {a['seconds']:.0f} s"
                " → waiting for approval"
            )
        else:
            out.append(f"{label}: statistics only ({a['reason']})")
        owner = f" → {a['owner']}" if a["owner"] else ""
        out.append(f"answer: {a['cause']}{owner}")
    return out


def _pair(a: dict, s: dict | None) -> dict:
    """A paid action with the statistics-only answer for its day and metric (D-089); None
    for a statistics-only action, or when the statistics run has no such action."""
    if a["kind"] != "paid" or s is None:
        return {**a, "statistics": None, "agreement": None}

    def side(x: dict) -> str | None:
        return None if x["abstained"] else x["cause"]

    stats = {k: s[k] for k in ("cause", "owner", "verdict", "seconds")}
    kind = agreement_kind(side(s), s["owner"], side(a), a["owner"])
    return {**a, "statistics": stats, "agreement": {"kind": kind}}


def tally(actions: list[dict], kind: str | None = None) -> dict[str, int]:
    out = {"right": 0, "wrong": 0, "not scored": 0, "false alarm": 0}
    for a in actions:
        if a["verdict"] and (kind is None or a["kind"] == kind):
            out[a["verdict"]] += 1
    return out


def build(run_dir: Path, config: DatasetConfig, statistics_dir: Path | None = None) -> dict:
    run = json.loads((run_dir / "run.json").read_text(encoding="utf-8"))
    has_stats = statistics_dir is not None and (statistics_dir / "days.jsonl").is_file()
    by_day = {}  # the statistics run's actions, by day and metric
    if has_stats:
        for d in _lines(statistics_dir / "days.jsonl"):
            for a in d["actions"]:
                by_day[(d["day"], a["metric"])] = _action(statistics_dir, a)
    days, every = [], []
    for d in _lines(run_dir / "days.jsonl"):
        actions = [
            _pair(_action(run_dir, a), by_day.get((d["day"], a["metric"]))) for a in d["actions"]
        ]
        every += actions
        metrics = {}
        for name, m in d["metrics"].items():
            low, high = band_values(m, config.metrics[name].change_as)
            metrics[name] = {"value": m["value"], "low": low, "high": high, "status": m["status"]}
        day = date.fromisoformat(d["day"])
        days.append(
            {
                "day": d["day"],
                "weekday": f"{day:%a}",
                "rows": d["rows_loaded"],
                "load_status": d["load_status"],
                "fault": d["fault"],
                "metrics": metrics,
                "incidents": d["incidents"],
                "actions": actions,
                "log": _log(d, actions, config),
            }
        )
    incidents = []
    for path in sorted((run_dir / "incidents").glob("*.json")):
        i = json.loads(path.read_text(encoding="utf-8"))
        incidents.append(
            {
                "id": i["id"],
                "metric": i["metric"],
                "opened": i["opened"],
                "last": max(e["day"] for e in i["entries"]) if i["entries"] else i["opened"],
                "paid": i["paid"],
            }
        )
    paid = [a for a in every if a["kind"] == "paid"]
    totals = run["totals"]
    statistics = None
    if has_stats:
        statistics = {"run": statistics_dir.name, "tally": tally(list(by_day.values()))}
    return {
        "run": {
            "id": run["run_id"],
            "days": totals["days"],
            "investigations": totals["investigations"],
            "usd": totals["usd"],
            "model_calls": totals["model_calls"],
            "seconds": totals["seconds"],
            "per_paid_usd": sum(a["usd"] for a in paid) / len(paid) if paid else None,
            "per_paid_seconds": sum(a["seconds"] for a in paid) / len(paid) if paid else None,
            "faults": run["faults"],
        },
        "metrics": [
            {"name": n, "label": LABELS.get(n, n), "change_as": m.change_as}
            for n, m in config.metrics.items()
        ],
        "days": days,
        "incidents": incidents,
        "stories": [
            {"day": day, "metric": metric, "title": title, "text": text}
            for day, metric, title, text in STORIES
            if any(d["day"] == day for d in days)
        ],
        "tally": tally(every),
        "tally_paid": tally(every, "paid"),
        "statistics": statistics,
    }


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(prog="python -m scripts.export_airline_data")
    p.add_argument("--run", required=True)
    p.add_argument("--statistics-run", help="a model-off run of the same days, for comparison")
    p.add_argument("--out", type=Path, default=paths.repo_root() / "site" / "data" / "airline.json")
    args = p.parse_args(argv)
    runs = paths.data_dir() / "runs" / "replay"
    data = build(
        runs / args.run,
        load_config(paths.dataset_dir(DATASET)),
        runs / args.statistics_run if args.statistics_run else None,
    )
    args.out.write_text(json.dumps(data, indent=1) + "\n", encoding="utf-8")
    print(f"written to {args.out}: {len(data['days'])} days, {data['run']['investigations']} paid")


if __name__ == "__main__":
    main()
