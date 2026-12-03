"""One command replays the days and saves every one (D-082, spec 5.4, 5.8, 5.9). The toy
shop, landed a day at a time; a scripted model; no waiting."""

import json
from datetime import timedelta

import pytest

from agent.agent_classify import ClassProposal
from agent.draft import Draft
from agent.hypothesize import HypothesisSet
from agent.llm import FakeClient
from agent.load import LoadError
from agent.record import Pair
from replay.__main__ import main
from replay.incidents import Incident
from replay.run import Settings, new_run, previous_record, run_days
from replay.state import ReplayState
from tests import toy
from tests.agent_steps import proposed, step
from tests.replay_world import drop_north, write_archive, write_config

WED = toy.WED
START, END = WED - timedelta(days=2), WED + timedelta(days=3)
NORTH = Pair(dimension="region", segment="north")


def scripted(loop=None):
    def make(budget):
        return FakeClient(
            {
                "hypothesize": [HypothesisSet(hypotheses=[proposed([NORTH], "north did it")])],
                "test_loop": list(loop or [step("finish")]),
                "classify": [
                    ClassProposal(
                        cause_type="internal_business_change", object=None, cause_id="unknown"
                    )
                ],
                "draft": [Draft(text="Sales moved {ev:baseline.change}.")],
            }
        )

    return make


def settings_for(tmp_path, drop=None, docs=(), **changes):
    corpus = tmp_path / "corpus"
    corpus.mkdir()
    for name, text in docs:
        (corpus / name).write_text(text, encoding="utf-8")
    settings = Settings(
        dataset="toy_daily",
        start=START,
        end=END,
        speed=0,
        model_on=True,
        max_usd=1.0,
        config_dir=write_config(tmp_path / "config"),
        context_src=toy.DAY_DIR / "context",
        corpus_dir=corpus,
        dashboards_dir=toy.DAY_DIR / "dashboards",
        archive_dir=write_archive(tmp_path / "archive", drop),
        work_root=tmp_path / "work",
        runs_root=tmp_path / "runs",
    )
    return settings.model_copy(update=changes)


def replay(settings, llm_factory=None):
    state = new_run(settings)
    run_days(state, settings, llm_factory or scripted(), sleep=lambda s: None)
    return settings.runs_root / state.run_id


def days(out):
    return [json.loads(x) for x in (out / "days.jsonl").read_text(encoding="utf-8").splitlines()]


def record(out, name):
    return json.loads((out / "records" / f"{name}.json").read_text(encoding="utf-8"))


def test_a_quiet_week_saves_a_line_a_day_and_no_records(tmp_path):
    out = replay(settings_for(tmp_path))
    lines = days(out)
    assert [d["day"] for d in lines] == [
        (START + timedelta(days=i)).isoformat() for i in range((END - START).days + 1)
    ]
    assert all(d["rows_loaded"] > 0 and d["load_status"] == "success" for d in lines)
    assert all(d["metrics"]["sales"]["status"] == "no_real_change" for d in lines)
    assert not any(d["actions"] or d["incidents"] for d in lines)
    assert not (out / "records").exists() or not list((out / "records").iterdir())
    run = json.loads((out / "run.json").read_text(encoding="utf-8"))
    assert run["settings"]["dataset"] == "toy_daily" and run["archive_fingerprint"]
    assert run["totals"]["days"] == len(lines) and run["totals"]["usd"] == 0
    assert run["faults"] == {"skip_days": [], "double_days": []}


def test_a_planted_drop_opens_an_incident_and_pauses_for_approval(tmp_path):
    out = replay(settings_for(tmp_path, drop=drop_north(WED)))
    (line,) = [d for d in days(out) if d["day"] == WED.isoformat()]
    assert line["metrics"]["sales"]["status"] == "moved"
    (sales,) = [a for a in line["actions"] if a["metric"] == "sales"]
    assert sales["action"] == "investigation" and sales["reason"] == "first day"
    saved = record(out, f"sales_{WED}")
    assert saved["status"] == "waiting for approval"
    assert saved["draft"] and saved["investigation"]["review"] is None
    assert saved["investigation"]["answer"]["cause_type"] == "internal_business_change"
    assert not list(tmp_path.rglob("outbox")) and not list(tmp_path.rglob("from_review"))
    assert "approved" not in json.dumps(
        [record(out, p.stem) for p in (out / "records").glob("*.json")]
    )
    incident = json.loads(
        (out / "incidents" / f"{sales['incident']}.json").read_text(encoding="utf-8")
    )
    assert (
        incident["metric"] == "sales"
        and incident["entries"][0]["record"] == f"records/sales_{WED}.json"
    )


def test_later_days_of_the_incident_follow_rule_a(tmp_path):
    out = replay(settings_for(tmp_path, drop=drop_north(WED, WED + timedelta(days=1))))
    by_day = {d["day"]: {a["metric"]: a for a in d["actions"]} for d in days(out)}
    first, second = (
        by_day[WED.isoformat()]["sales"],
        by_day[(WED + timedelta(days=1)).isoformat()]["sales"],
    )
    assert (first["action"], first["reason"]) == ("investigation", "first day")
    assert (second["action"], second["reason"]) == (
        "statistics",
        "same picture as the last investigation",
    )
    assert record(out, f"sales_{WED + timedelta(days=1)}")["status"] == "statistics only"
    changed = record(out, f"sales_{WED + timedelta(days=1)}")["what_changed"]
    assert changed["then_day"] == WED.isoformat()
    quiet = by_day[(WED + timedelta(days=2)).isoformat()]["sales"]
    assert (quiet["action"], quiet["reason"]) == ("statistics", "quiet day")
    closing = next(d for d in days(out) if d["day"] == (WED + timedelta(days=3)).isoformat())
    assert {"id": first["incident"], "metric": "sales", "state": "closed"} in closing["incidents"]
    assert "sales" not in {a["metric"] for a in closing["actions"]}


def test_a_stopped_day_is_redone_once(tmp_path):
    settings = settings_for(tmp_path, drop=drop_north(WED))
    state = new_run(settings)
    calls = []

    def stopping(budget):
        calls.append(budget)
        if len(calls) == 1:
            return FakeClient({"hypothesize": [KeyboardInterrupt()]})
        return scripted()(budget)

    with pytest.raises(KeyboardInterrupt):
        run_days(state, settings, stopping, sleep=lambda s: None)
    out = settings.runs_root / state.run_id
    saved = ReplayState.load(settings.work_root / state.run_id / "state.json")
    assert saved.last_day == WED - timedelta(days=1)
    run_days(saved, settings, stopping, sleep=lambda s: None)
    assert [d["day"] for d in days(out)].count(WED.isoformat()) == 1
    landing = settings.work_root / state.run_id / "landing" / "sales"
    assert [p.name for p in landing.glob(f"{WED}*")] == [f"{WED}.parquet"]
    log = (settings.work_root / state.run_id / "context" / "pipeline_runs.jsonl").read_text(
        encoding="utf-8"
    )
    assert log.count(f'"run_date": "{WED}"') == 1


def test_a_skipped_day_reads_as_a_data_bug(tmp_path):
    out = replay(settings_for(tmp_path, model_on=False, skip_days=[WED]))
    (line,) = [d for d in days(out) if d["day"] == WED.isoformat()]
    assert (line["rows_loaded"], line["load_status"], line["fault"]) == (0, "failed", "skip")
    assert (
        record(out, f"sales_{WED}")["investigation"]["answer"]["cause_type"] == "pipeline_data_bug"
    )
    run_dir = tmp_path / "work" / out.name
    runs = [
        json.loads(x)
        for x in (run_dir / "context" / "pipeline_runs.jsonl")
        .read_text(encoding="utf-8")
        .splitlines()
    ]
    (skipped,) = [r for r in runs if r["run_date"] == WED.isoformat()]
    assert skipped["status"] == "failed" and skipped["simulated"] is True


def test_a_run_id_is_never_reused(tmp_path):
    settings = settings_for(tmp_path, end=START)
    first = new_run(settings)
    second = new_run(settings)
    assert (first.run_id, second.run_id) == ("r001", "r002")


LATE = """---
id: incident-late-north
kind: incident
title: North shop sales fell, a later write-up
valid_from: {day}
valid_to: {day}
published: {published}
simulated: true
---
North sales fell sharply; a write-up of the north drop.
"""


def test_nothing_after_the_clock_is_visible(tmp_path):
    docs = [
        ("late.md", LATE.format(day=WED, published=END + timedelta(days=30))),
        (
            "early.md",
            LATE.replace("incident-late-north", "incident-early-north").format(
                day=WED, published=WED
            ),
        ),
    ]
    loop = [step("call_tool", "search_docs", {"query": "north sales"}), step("finish")]
    out = replay(settings_for(tmp_path, drop=drop_north(WED), docs=docs), scripted(loop))
    saved = json.dumps([record(out, p.stem) for p in (out / "records").glob("*.json")])
    assert "incident-early-north" in saved  # the search ran and found what was public
    assert "incident-late-north" not in saved
    landing = tmp_path / "work" / out.name / "landing" / "sales"
    assert max(p.name[:10] for p in landing.glob("*.parquet")) == END.isoformat()


def test_model_on_needs_the_api_switch(tmp_path, monkeypatch, capsys):
    monkeypatch.delenv("SHERLOG_ALLOW_API", raising=False)
    assert main(["--dataset", "toy_daily", "--reset", "--model", "on", "--no-env"]) != 0
    assert "SHERLOG_ALLOW_API=1" in capsys.readouterr().err


def test_a_doubled_day_reads_as_a_data_bug(tmp_path):
    """A planted double load (owner, 2026-12-03): both log lines say success, so only the
    data can show it; the record names the table's data bug."""
    out = replay(settings_for(tmp_path, model_on=False, double_days=[WED]))
    (line,) = [d for d in days(out) if d["day"] == WED.isoformat()]
    assert (line["load_status"], line["fault"]) == ("success", "double")
    assert line["metrics"]["sales"]["status"] == "moved"
    answer = record(out, f"sales_{WED}")["investigation"]["answer"]
    assert (answer["cause_type"], answer["object"]) == ("pipeline_data_bug", "sales")
    assert answer["owners"] == ["shop-data"]


def test_a_run_whose_setup_fails_says_why_and_keeps_no_run_id(tmp_path):
    """Final review I1: no archive -> a plain error, and the run id is not used up."""
    settings = settings_for(tmp_path, end=START)
    empty = tmp_path / "no_archive"
    empty.mkdir()
    with pytest.raises(ValueError, match="no archive file"):
        new_run(settings.model_copy(update={"archive_dir": empty}))
    assert not (tmp_path / "runs" / "r001").exists() and not (tmp_path / "work" / "r001").exists()
    assert new_run(settings).run_id == "r001"


def test_the_command_turns_a_setup_failure_into_one_line(monkeypatch, capsys):
    def broken(settings):
        raise LoadError("sales/*.parquet: no files found in somewhere")

    monkeypatch.setattr("replay.__main__.new_run", broken)
    assert main(["--dataset", "toy_daily", "--reset", "--no-env"]) == 2
    err = capsys.readouterr().err
    assert "no files found" in err and "Traceback" not in err


def test_money_spent_on_a_stopped_day_is_kept(tmp_path):
    """Final review I2: an investigation that spent and was then stopped still counts."""
    settings = settings_for(tmp_path, drop=drop_north(WED))
    state = new_run(settings)

    class Spends:
        def __init__(self, budget):
            self.budget, self.usage = budget, []

        def complete(self, schema, system, user, *, step):
            self.budget.charge(0.05)
            raise KeyboardInterrupt

    with pytest.raises(KeyboardInterrupt):
        run_days(state, settings, Spends, sleep=lambda s: None)
    saved = ReplayState.load(settings.work_root / state.run_id / "state.json")
    assert saved.usd == pytest.approx(0.05)
    assert saved.last_day == WED - timedelta(days=1)
    run_days(saved, settings, scripted(), sleep=lambda s: None)
    run = json.loads((settings.runs_root / state.run_id / "run.json").read_text(encoding="utf-8"))
    assert run["totals"]["usd"] == pytest.approx(0.05)


def test_a_paid_report_says_what_changed_since_the_last_report():
    """Final review M3: a paid day compares with the last paid report; a statistics day
    with the last saved record of either kind (spec 5.8)."""
    incident = Incident(
        id="i001",
        metric="sales",
        opened=WED,
        days=[WED],
        quiet=0,
        closed=None,
        paid=1,
        last_picture=None,
        last_record="records/sales_2024-06-27.json",
        last_report="records/sales_2024-06-26.json",
    )
    assert previous_record(incident, "investigation") == "records/sales_2024-06-26.json"
    assert previous_record(incident, "statistics") == "records/sales_2024-06-27.json"
