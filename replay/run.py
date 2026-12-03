"""The replay loop (D-082, spec 5.4, 5.8 and 5.9).

`new_run` makes a run: a new id, an empty landing folder, the run's own copy of the company
context, the history before the first day landed (the backfill), and a database of views
over the landing folder. `run_days` then does one simulated day at a time: land the day
and log the load, check every metric, step each metric's incident, and on an open
incident's day run the free statistics and, when rule A says so, the paid investigation to
its approval pause. Nothing is approved and nothing is delivered.

A day's results are saved when the day is done: a line in `days.jsonl`, then the state.
A run stopped part-way through a day redoes that day once when resumed: the day's log
lines, landing files and saved lines are cleared before it starts again.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path

from pydantic import BaseModel

from agent import paths
from agent.config import DatasetConfig, load_config
from agent.context import RunContext, open_context
from agent.corpus import definition_docs, load_corpus
from agent.graph import build_graph
from agent.llm import Budget, LLMClient
from agent.load import load_dataset
from agent.record import Alert, Investigation
from agent.retrieve import INDEX_FILE, build_index
from agent.runner import run_b1
from agent.trace import Tracer
from replay.changed import what_changed
from replay.check import daily_check
from replay.incidents import Incident, decide, picture, step_incident
from replay.land import backfill, land_day, log_load
from replay.state import ReplayState

WAITING = "waiting for approval"
STATISTICS = "statistics only"
CONTEXT_FILES = ("owners.yaml", "events.yaml", "changelog.jsonl")


class Settings(BaseModel):
    dataset: str
    start: date
    end: date
    speed: float = 60.0  # seconds per simulated day; 0 means no wait
    model_on: bool = False
    max_usd: float = 1.0  # the whole run
    per_investigation_usd: float = 0.15  # one paid investigation (MAX_USD_PER_RUN)
    skip_days: list[date] = []  # planted faults, marked simulated in the log
    double_days: list[date] = []
    # Where things live; None means the project's usual folder for the dataset.
    config_dir: Path | None = None
    context_src: Path | None = None
    corpus_dir: Path | None = None
    dashboards_dir: Path | None = None
    archive_dir: Path | None = None
    work_root: Path | None = None  # landing folders, contexts, databases, state
    runs_root: Path | None = None  # what is saved for the website


@dataclass(frozen=True)
class Where:
    config: Path
    context_src: Path
    corpus: Path
    dashboards: Path | None
    archive: Path
    work: Path
    out: Path


def where(settings: Settings, run_id: str) -> Where:
    d = settings.dataset
    dashboards = settings.dashboards_dir or paths.dashboards_dir(d)
    return Where(
        config=settings.config_dir or paths.dataset_dir(d),
        context_src=settings.context_src or paths.context_src_dir(d),
        corpus=settings.corpus_dir or paths.repo_root() / "corpus" / d,
        dashboards=dashboards if dashboards.is_dir() else None,
        archive=settings.archive_dir or paths.data_dir() / "archive" / d,
        work=(settings.work_root or paths.data_dir() / "replay") / run_id,
        out=(settings.runs_root or paths.data_dir() / "runs" / "replay") / run_id,
    )


def _pipeline(config: DatasetConfig) -> str:
    """The pipeline that loads the replayed table (the config check makes sure there is one)."""
    return next(n for n, p in config.pipelines.items() if p.table == config.replay.table)


def _new_id(settings: Settings) -> str:
    """The first run id not used before; taken by making its saved-runs folder."""
    n = 1
    while True:
        w = where(settings, f"r{n:03d}")
        if not w.out.exists() and not w.work.exists():
            w.out.mkdir(parents=True)
            return f"r{n:03d}"
        n += 1


def _fingerprint(archive: Path) -> str:
    files = sorted(archive.glob("*.parquet"))
    listed = "\n".join(f"{p.name} {p.stat().st_size}" for p in files)
    return hashlib.sha256(listed.encode()).hexdigest()[:16]


def _commit() -> str:
    try:
        done = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            cwd=paths.repo_root(),
            capture_output=True,
            text=True,
            check=False,
        )
    except OSError:
        return "unknown"
    return done.stdout.strip() or "unknown"


def _write_json(path: Path, data) -> None:
    """Through a temporary name, so a reader never sees half a file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(data, indent=2, default=str), encoding="utf-8")
    os.replace(tmp, path)


def new_run(settings: Settings) -> ReplayState:
    """Make a new run, land the history before its first day, and build its database."""
    config = load_config(where(settings, "-").config)
    if config.replay is None:
        raise ValueError(f"{settings.dataset} has no replay setting in its dataset.yaml")
    archive = where(settings, "-").archive
    missing = [
        m
        for m in _months(config.data_start, settings.end)
        if not (archive / f"{m}.parquet").is_file()
    ]
    if missing:
        raise ValueError(
            f"no archive file for {', '.join(missing)} in {archive}; download the archive first"
        )
    run_id = _new_id(settings)
    w = where(settings, run_id)
    try:
        return _set_up(settings, config, run_id, w)
    except BaseException:
        shutil.rmtree(w.work, ignore_errors=True)  # a failed set-up keeps no run id
        shutil.rmtree(w.out, ignore_errors=True)
        raise


def _months(first: date, last: date) -> list[str]:
    out, day = [], first.replace(day=1)
    while day <= last:
        out.append(f"{day:%Y-%m}")
        day = (day + timedelta(days=32)).replace(day=1)
    return out


def _set_up(settings: Settings, config: DatasetConfig, run_id: str, w: Where) -> ReplayState:
    context = w.work / "context"
    context.mkdir(parents=True)
    for name in CONTEXT_FILES:
        if (w.context_src / name).is_file():
            shutil.copy(w.context_src / name, context / name)
    build_index(load_corpus(w.corpus) + definition_docs(config), context / INDEX_FILE)
    (context / "pipeline_runs.jsonl").touch()
    landing = w.work / "landing"
    last = settings.start - timedelta(days=1)
    if last >= config.data_start:
        backfill(
            w.archive, landing, context, config.replay, _pipeline(config), config.data_start, last
        )
    load_dataset(config, landing, w.work / "live.duckdb")
    state = ReplayState(
        run_id=run_id,
        start=settings.start,
        end=settings.end,
        last_day=None,
        incidents=[],
        next_incident=1,
        usd=0.0,
        settings=settings.model_dump(mode="json"),
    )
    state.save(w.work / "state.json")
    _write_run_json(
        settings, w, state, totals={"days": 0, "seconds": 0.0, "usd": 0.0, "model_calls": 0}
    )
    return state


def _write_run_json(settings: Settings, w: Where, state: ReplayState, totals: dict) -> None:
    _write_json(
        w.out / "run.json",
        {
            "run_id": state.run_id,
            "settings": settings.model_dump(mode="json"),
            "archive_fingerprint": _fingerprint(w.archive),
            "commit": _commit(),
            "totals": totals,
            "faults": {
                "skip_days": [d.isoformat() for d in settings.skip_days],
                "double_days": [d.isoformat() for d in settings.double_days],
            },
            "simulated_parts": "the load log's planted faults, the owners file, the change log",
        },
    )


def pause_at_approval(
    ctx: RunContext, llm: LLMClient, alert: Alert, folder: Path, run_id: str, tracer=None
) -> tuple[Investigation, str]:
    """Run the graph to its approval pause and return the record and the draft. The graph is
    never resumed, so `deliver` never runs: nothing is approved, sent or written to an outbox."""
    thread = f"{run_id}_{alert.metric}_{alert.week_start}"
    graph = build_graph(ctx, llm, "agent", tracer, folder, folder, thread)
    result = graph.invoke(
        {"inv": Investigation(dataset=ctx.config.dataset, alert=alert).model_dump(mode="json")},
        {"configurable": {"thread_id": thread}},
    )
    inv = Investigation.model_validate(result["inv"])
    return inv, result["__interrupt__"][0].value["report"]


def _read_lines(path: Path) -> list[dict]:
    if not path.is_file():
        return []
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x]


def _keep_before(path: Path, key: str, day: date) -> None:
    """Drop lines dated on or after `day` (what a stopped day left behind)."""
    lines = _read_lines(path)
    kept = [x for x in lines if x[key] < day.isoformat()]
    if len(kept) != len(lines):
        tmp = path.with_name(path.name + ".tmp")
        tmp.write_text("".join(json.dumps(x) + "\n" for x in kept), encoding="utf-8")
        os.replace(tmp, path)


def _land(
    w: Where, config: DatasetConfig, settings: Settings, day: date
) -> tuple[int, str, str | None]:
    rc, pipeline, context = config.replay, _pipeline(config), w.work / "context"
    landing = w.work / "landing"
    (landing / rc.table / f"{day.isoformat()}-again.parquet").unlink(missing_ok=True)
    if day in settings.skip_days:
        (landing / rc.table / f"{day.isoformat()}.parquet").unlink(missing_ok=True)
        log_load(context, pipeline, rc.table, day, 0, "failed", simulated=True)
        return 0, "failed", "skip"
    double = day in settings.double_days
    rows = land_day(w.archive, landing, rc, day, double=double)
    for _ in range(2 if double else 1):
        log_load(context, pipeline, rc.table, day, rows, "success", simulated=double)
    return rows, "success", "double" if double else None


def _act(
    ctx: RunContext,
    w: Where,
    settings: Settings,
    state: ReplayState,
    incident: Incident,
    day: date,
    alerted: bool,
    llm_factory: Callable[[Budget], LLMClient],
    total: Budget,
) -> tuple[Incident, dict]:
    """The day's work on one open incident: statistics, and the investigation if rule A says so."""
    started = time.perf_counter()
    alert = Alert(metric=incident.metric, week_start=day)
    b1 = run_b1(alert, ctx)
    now = picture(b1)
    if alerted:
        usd_left = settings.max_usd - state.usd - settings.per_investigation_usd
        action, reason = decide(incident, now, settings.model_on, usd_left)
    else:
        action, reason = "statistics", "quiet day"
    name = f"{incident.metric}_{day.isoformat()}"
    usd, calls = 0.0, 0
    if action == "investigation":
        budget = Budget(settings.per_investigation_usd, parent=total)
        llm = llm_factory(budget)
        trace = w.out / "records" / f"{name}.trace.jsonl"
        trace.unlink(missing_ok=True)
        inv, draft = pause_at_approval(
            ctx, llm, alert, w.work / "graph", state.run_id, Tracer(trace)
        )
        usd, calls, status = budget.spent, len(llm.usage), WAITING
        incident = incident.model_copy(update={"paid": incident.paid + 1, "last_picture": now})
    else:
        inv, draft, status = b1, None, STATISTICS
    earlier = previous_record(incident, action)
    before = (
        Investigation.model_validate(
            json.loads((w.out / earlier).read_text(encoding="utf-8"))["investigation"]
        )
        if earlier
        else None
    )
    changed = what_changed(before, inv) if before is not None else None
    record = f"records/{name}.json"
    _write_json(
        w.out / record,
        {
            "status": status,
            "reason": reason,
            "draft": draft,
            "what_changed": changed,
            "investigation": inv.model_dump(mode="json"),
        },
    )
    update = {"last_record": record}
    if action == "investigation":
        update["last_report"] = record
    incident = incident.model_copy(update=update)
    entry = {
        "metric": incident.metric,
        "incident": incident.id,
        "action": action,
        "reason": reason,
        "record": record,
        "usd": usd,
        "model_calls": calls,
        "seconds": round(time.perf_counter() - started, 3),
    }
    return incident, {**entry, "status": status, "what_changed": changed}


def previous_record(incident: Incident, action: str) -> str | None:
    """What a day's "what changed" compares with (spec 5.8): a paid report, the last paid
    report; a statistics day, the last saved record of either kind."""
    return incident.last_report if action == "investigation" else incident.last_record


def _save_incident(w: Where, incident: Incident, day: date, entry: dict | None) -> None:
    path = w.out / "incidents" / f"{incident.id}.json"
    entries = json.loads(path.read_text(encoding="utf-8"))["entries"] if path.is_file() else []
    entries = [e for e in entries if e["day"] < day.isoformat()]  # a redone day replaces itself
    if entry is not None:
        entries.append({"day": day.isoformat(), **entry})
    _write_json(path, {**incident.model_dump(mode="json"), "entries": entries})


def _one_day(
    state: ReplayState,
    settings: Settings,
    w: Where,
    config: DatasetConfig,
    day: date,
    llm_factory: Callable[[Budget], LLMClient],
    total: Budget,
) -> tuple[ReplayState, dict]:
    state = state.model_copy(deep=True)
    rows, load_status, fault = _land(w, config, settings, day)
    line = {"day": day.isoformat(), "rows_loaded": rows, "load_status": load_status, "fault": fault}
    with open_context(
        w.work / "live.duckdb", config, w.work / "context", w.dashboards, as_of=day
    ) as ctx:
        results = daily_check(ctx, day)
        line["metrics"] = {
            m: {
                "value": b.value,
                "change": b.change,
                "low": b.low,
                "high": b.high,
                "status": b.status,
            }
            for m, b in results.items()
        }
        line["incidents"], line["actions"] = [], []
        for metric, b in results.items():
            alerted = b.status == "moved"
            i = next(
                (
                    k
                    for k, x in enumerate(state.incidents)
                    if x.metric == metric and x.closed is None
                ),
                None,
            )
            before = state.incidents[i] if i is not None else None
            incident = step_incident(before, metric, day, alerted, f"i{state.next_incident:03d}")
            if incident is None:
                continue
            if before is None:
                state.next_incident += 1
                state.incidents.append(incident)
                i, label = len(state.incidents) - 1, "opened"
            else:
                label = "closed" if incident.closed else "open"
            entry = None
            if incident.closed is None:
                incident, entry = _act(
                    ctx, w, settings, state, incident, day, alerted, llm_factory, total
                )
                state.usd += entry["usd"]
                line["actions"].append({k: v for k, v in entry.items() if k != "what_changed"})
            state.incidents[i] = incident
            line["incidents"].append({"id": incident.id, "metric": metric, "state": label})
            _save_incident(w, incident, day, entry)
    return state.model_copy(update={"last_day": day}), line


def run_days(
    state: ReplayState,
    settings: Settings,
    llm_factory: Callable[[Budget], LLMClient],
    sleep: Callable[[float], None] = time.sleep,
) -> ReplayState:
    """Replay from the day after the last one done to the end. A day's results are saved
    only once the day is done; a stop part-way through redoes that day on resume."""
    w = where(settings, state.run_id)
    config = load_config(w.config)
    total = Budget(settings.max_usd)
    total.spent = state.usd
    days_file = w.out / "days.jsonl"
    while (day := state.next_day()) is not None:
        started = time.perf_counter()
        _keep_before(days_file, "day", day)
        _keep_before(w.work / "context" / "pipeline_runs.jsonl", "run_date", day)
        try:
            state, line = _one_day(state, settings, w, config, day, llm_factory, total)
        except BaseException:
            # the day is redone on resume, but money already spent stays spent (final review I2)
            state.model_copy(update={"usd": total.spent}).save(w.work / "state.json")
            raise
        line["seconds"] = round(time.perf_counter() - started, 3)
        with open(days_file, "a", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps(line) + "\n")
        state.save(w.work / "state.json")
        print(_summary(line))
        if settings.speed and state.next_day() is not None:
            sleep(max(0.0, settings.speed - (time.perf_counter() - started)))
    lines = _read_lines(days_file)
    actions = [a for x in lines for a in x["actions"]]
    totals = {
        "days": len(lines),
        "seconds": round(sum(x["seconds"] for x in lines), 3),
        "usd": round(state.usd, 6),
        "model_calls": sum(a["model_calls"] for a in actions),
        "investigations": sum(a["action"] == "investigation" for a in actions),
    }
    _write_run_json(settings, w, state, totals)
    return state


def _summary(line: dict) -> str:
    moved = [m for m, v in line["metrics"].items() if v["status"] == "moved"]
    did = ", ".join(f"{a['metric']}: {a['action']} ({a['reason']})" for a in line["actions"])
    return (
        f"{line['day']}: {line['rows_loaded']:,} rows ({line['load_status']})"
        f"; alerts: {', '.join(moved) or 'none'}" + (f"; {did}" if did else "")
    )
