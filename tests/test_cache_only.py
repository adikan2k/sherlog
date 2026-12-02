"""The cache-only eval (D-080): saved replies only, a miss is an error, nothing is sent, and
the saved runs in runs/eval are never touched."""

from contextlib import nullcontext

import pytest

from agent.record import Alert
from evals.cli import main
from evals.recipes import Case, Labels
from evals.runner import Job, run_eval
from tests import toy


@pytest.fixture
def job(broken):
    ctx = broken(toy.DROP_NORTH_70)
    case = Case(
        id="toy-001",
        dataset="toy",
        split="dev",
        template="segment_drop",
        seed="cache-only",
        alert=Alert(metric="sales", week_start=toy.WEEK25),
        params={},
        labels=Labels(cause_type="internal_business_change", owner=[], why="unknown"),
    )
    return Job(case=case, open=lambda: nullcontext(ctx))


@pytest.fixture
def result(job, tmp_path, monkeypatch):
    monkeypatch.setenv("SHERLOG_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.delenv("SHERLOG_ALLOW_API", raising=False)
    return run_eval([job], ["agent"], 1, 1.0, 0.15, "gpt-6-luna", cache_only=True)


def test_cache_only_counts_a_missing_reply_as_an_error(result, tmp_path):
    (score,) = result.scores
    assert score.error.startswith("ReplayMiss")
    assert score.usd == 0 and result.spent == 0
    assert not (tmp_path / "data" / "runs" / "eval").exists()


def test_cache_only_writes_to_its_own_folder(result, tmp_path):
    assert (tmp_path / "data" / "runs" / "cache_only" / "scores.jsonl").is_file()


def test_the_cli_allows_cache_only_without_the_api_switch_and_only_on_dev(
    tmp_path, monkeypatch, capsys
):
    monkeypatch.delenv("SHERLOG_ALLOW_API", raising=False)
    monkeypatch.setattr("evals.cli.load_env", lambda: None)
    monkeypatch.setattr("evals.cli.paths.repo_root", lambda: tmp_path)  # no cases to build
    base = ["eval", "--dataset", "nothing", "--rows", "agent", "--max-usd", "1", "--cache-only"]

    assert main([*base, "--split", "heldout"]) == 2
    assert "heldout" in capsys.readouterr().err
    assert main([*base, "--split", "dev", "--crash-only"]) == 2
    capsys.readouterr()
    assert main([*base, "--split", "dev"]) == 2  # past the switch check: no cases
    assert "SHERLOG_ALLOW_API" not in capsys.readouterr().err
