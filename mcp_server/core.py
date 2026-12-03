"""What the MCP tools do, without the protocol (decision D-077).

An investigation runs the same graph the CLI runs and stops at the approval pause: the
graph is never resumed, so `deliver` never runs, nothing reaches an owner's outbox and no
correction case is written. The draft comes back marked "pending approval" and is saved
under the server's own folder. A person approves it on the CLI.

Every refusal is a `Refused` with one plain sentence the calling model can act on.
Caller input is untrusted (CLAUDE.md): there is no free text, and every field is checked
before anything is built or spent.
"""

import json
import os
import re
import threading
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import duckdb

from agent import paths
from agent.cli import check_request
from agent.config import load_config
from agent.context import open_context
from agent.graph import build_graph
from agent.llm import Budget, LLMClient, ModelUnavailable
from agent.record import Investigation

PENDING = "pending approval"
REPORT_ID = re.compile(r"[a-z0-9_]{1,64}_\d{4}-\d{2}-\d{2}_\d{1,6}")


class Refused(Exception):
    """A request the server will not carry out; the message says why, in one sentence."""


@dataclass(frozen=True)
class Source:
    """Where one dataset's config, database, company context and dashboards live."""

    config_dir: Path
    db: Path
    context: Path
    dashboards: Path | None = None


def default_sources() -> dict[str, Source]:
    """Every dataset with a config folder and a loaded database."""
    found = {}
    for folder in sorted((paths.repo_root() / "semantic").iterdir()):
        if (folder / "dataset.yaml").is_file() and paths.base_db(folder.name).is_file():
            found[folder.name] = Source(
                config_dir=folder,
                db=paths.base_db(folder.name),
                context=paths.data_dir() / folder.name / "base" / "context",
                dashboards=paths.dashboards_dir(folder.name),
            )
    return found


@dataclass
class Sherlog:
    """The server's state: the datasets it may open, how it builds a model client, where
    it saves drafts, and the money it may spend in all (`budget`) and per run."""

    sources: dict[str, Source]
    make_llm: Callable[[Budget], LLMClient]
    runs_dir: Path
    max_usd_per_run: float
    budget: Budget

    def __post_init__(self) -> None:
        self._lock = threading.Lock()  # two calls at once must not take the same report id

    def _no_datasets(self) -> Refused:
        return Refused(
            f"no dataset has a loaded database under {paths.data_dir()}; set SHERLOG_DATA_DIR "
            "in the server's environment to the folder that holds them"
        )

    def _spent(self) -> Refused:
        return Refused(
            f"the server's ${self.budget.max_usd:.2f} budget is spent (it is per process, "
            "not per day); restart the server to investigate more"
        )

    def list_metrics(self) -> list[dict]:
        if not self.sources:
            raise self._no_datasets()
        out = []
        for name, source in self.sources.items():
            config = load_config(source.config_dir)
            metrics = [
                {
                    "name": m.name,
                    "kind": m.kind,
                    "measures": m.numerator + (f" / {m.denominator}" if m.denominator else ""),
                    "change_as": m.change_as,
                    "dimensions": m.dimensions,
                }
                for m in config.metrics.values()
            ]
            out.append(
                {
                    "dataset": name,
                    "metrics": metrics,
                    "first_week": config.data_start.isoformat(),
                    "last_week": config.data_end.isoformat(),
                    "week": "a Monday, YYYY-MM-DD"
                    if config.grain == "week"
                    else "any day, YYYY-MM-DD (this dataset is daily)",
                }
            )
        return out

    def investigate(self, dataset: str, metric: str, week: str) -> dict:
        if not self.sources:
            raise self._no_datasets()
        source = self.sources.get(dataset)
        if source is None:
            raise Refused(
                f"unknown dataset {dataset}; choose one of: {', '.join(self.sources) or 'none'}"
            )
        request = check_request(dataset, metric, week, source.config_dir, source.db, source.context)
        if isinstance(request, str):
            raise Refused(request)
        config, alert, db_path, context_dir = request
        # a call the total turned away marks it exhausted; spending itself stops short of
        # the cap, so `spent` alone would almost never reach it (final review, issue 2)
        if self.budget.exhausted or self.budget.spent >= self.budget.max_usd:
            raise self._spent()
        run_budget = Budget(self.max_usd_per_run, parent=self.budget)
        try:
            llm = self.make_llm(run_budget)
        except ModelUnavailable as error:
            raise Refused(
                f"the model is not available ({error}); for this server, set "
                "SHERLOG_ALLOW_API=1 and OPENAI_API_KEY in its environment (the host's MCP "
                "config or .env)"
            ) from error

        folder = self.runs_dir / dataset
        with self._lock:
            folder.mkdir(parents=True, exist_ok=True)
            n = 1
            while (folder / f"{alert.metric}_{alert.week_start}_{n}.json").exists():
                n += 1
            report_id = f"{alert.metric}_{alert.week_start}_{n}"
            (folder / f"{report_id}.json").write_text("{}", encoding="utf-8")  # take the id

        path = folder / f"{report_id}.json"
        try:
            with open_context(db_path, config, context_dir, source.dashboards) as ctx:
                # deliver() is the only node that writes to these folders; it never runs here
                graph = build_graph(
                    ctx, llm, "agent", None, folder / "graph", folder / "graph", report_id
                )
                result = graph.invoke(
                    {"inv": Investigation(dataset=dataset, alert=alert).model_dump(mode="json")},
                    {"configurable": {"thread_id": report_id}},
                )
        except duckdb.Error as error:  # the host would otherwise see no reason at all
            path.unlink(missing_ok=True)
            reason = str(error).splitlines()[0]
            raise Refused(f"the investigation could not read {dataset}'s data: {reason}") from error
        except Exception:
            path.unlink(missing_ok=True)
            raise
        if run_budget.refused_by_parent:  # the server's total, not this run's cap, ran out
            path.unlink(missing_ok=True)
            raise self._spent()
        inv = Investigation.model_validate(result["inv"])
        pause = result["__interrupt__"][0].value  # the graph always stops at `approve`
        reply = _reply(report_id, inv, pause["report"], run_budget.spent)
        record = {"reply": reply, "investigation": inv.model_dump(mode="json")}
        draft = path.with_suffix(".tmp")
        draft.write_text(json.dumps(record, indent=2), encoding="utf-8")
        os.replace(draft, path)  # a reader never sees half a file
        return reply

    def get_report(self, report_id: str) -> dict:
        if not REPORT_ID.fullmatch(report_id):
            raise Refused(
                f"{report_id[:80]!r} is not a report id; use the report_id that "
                "investigate_alert returned, such as orders_2018-05-21_1"
            )
        for dataset in self.sources:
            path = self.runs_dir / dataset / f"{report_id}.json"
            if path.is_file():
                saved = json.loads(path.read_text(encoding="utf-8"))
                if "reply" in saved:
                    return saved["reply"]
        raise Refused(f"no report {report_id} on this server; investigate_alert makes one")


def _reply(report_id: str, inv: Investigation, text: str, spent: float) -> dict:
    a = inv.answer
    adj = inv.adjudication
    validity = adj.validity if adj is not None and adj.rerun else None
    alert = inv.alert
    command = (
        f"python -m agent.cli investigate --dataset {inv.dataset} "
        f"--metric {alert.metric} --week {alert.week_start}"
    )
    return {
        "status": PENDING,
        "report_id": report_id,
        "dataset": inv.dataset,
        "metric": alert.metric,
        "week": alert.week_start.isoformat(),
        "report": text,
        "cause_type": a.cause_type,
        "object": a.object,
        "segments": [f"{p.dimension} = {p.segment}" for p in a.pairs],
        "owners": a.owners,
        "confidence": a.confidence,
        "validity": validity,
        "stop_reason": inv.stop_reason,
        "usd": round(spent, 4),
        "to_approve": (
            f"A person approves, edits or rejects this draft with: {command}. "
            "It re-runs from the saved model replies and asks before delivering anything."
        ),
        "note": _note(validity, inv.stop_reason),
    }


def _note(validity: float | None, stop_reason: str | None) -> str:
    """What the reply can honestly say about its numbers (final review, issue 9)."""
    parts = ["Draft only: nothing has been sent to the owners."]
    if validity is None:
        parts.append("There was no cited evidence to re-run, so validity is not measured.")
    else:
        parts.append(
            "Every number in the report was computed by code, and the adjudicator re-ran the "
            f"cited evidence: {validity:.0%} re-ran to the same values."
        )
    if stop_reason == "budget reached":
        parts.append(
            "The model's budget ran out (budget reached), so code wrote this draft from its "
            "own checks; the approver's re-run on the command line may differ."
        )
    parts.append("The owners, change log and pipeline log are simulated.")
    return " ".join(parts)
