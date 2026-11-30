"""The investigate command: reading .env, asking the person at the terminal, and
failing cleanly when real API calls are off."""

from agent.cli import ask, main
from agent.env import load_env
from tests import toy

PAYLOAD = {"report": "Sales fell.", "answer": {}, "error": None}


def reader(*lines):
    it = iter(lines)
    return lambda prompt="": next(it)


def test_load_env_sets_missing_keys_only(tmp_path, monkeypatch):
    env = tmp_path / ".env"
    env.write_text(
        "# a comment\nSHERLOG_T1=from-file\nSHERLOG_T2 = 'quoted'\nSHERLOG_T3=\n", "utf-8"
    )
    monkeypatch.setenv("SHERLOG_T1", "already-set")
    monkeypatch.delenv("SHERLOG_T2", raising=False)
    monkeypatch.delenv("SHERLOG_T3", raising=False)
    load_env(env)
    import os

    assert os.environ["SHERLOG_T1"] == "already-set"
    assert os.environ["SHERLOG_T2"] == "quoted"
    assert "SHERLOG_T3" not in os.environ  # an empty value is not set
    monkeypatch.delenv("SHERLOG_T2")


def test_ask_approve():
    assert ask(PAYLOAD, read=reader("a"), write=lambda s: None) == {"action": "approve"}


def test_ask_edit():
    reply = ask(
        PAYLOAD,
        read=reader(
            "e",
            "pipeline_data_bug",
            "sales",
            "shop-data, regional-sales",
            "missing_load",
            "load failed",
        ),
        write=lambda s: None,
    )
    assert reply == {
        "action": "edit",
        "cause_type": "pipeline_data_bug",
        "object": "sales",
        "owners": ["shop-data", "regional-sales"],
        "cause_id": "missing_load",
        "reason": "load failed",
    }


def test_ask_reject_and_shows_a_refusal():
    shown = []
    reply = ask(
        {**PAYLOAD, "error": "unknown owner mars"},
        read=reader("r", "wrong week"),
        write=shown.append,
    )
    assert reply == {"action": "reject", "reason": "wrong week"}
    assert any("unknown owner mars" in s for s in shown)


def command(toy_db, tmp_path, *extra):
    return [
        "investigate",
        "--dataset",
        "toy",
        "--metric",
        "sales",
        "--week",
        str(toy.WEEK25),
        "--config",
        str(toy.TOY_DIR),
        "--db",
        str(toy_db),
        "--context",
        str(tmp_path / "context"),
        "--auto-approve",
        "--no-env",
        *extra,
    ]


def test_investigate_without_api_permission_fails_cleanly(
    toy_ctx, toy_db, tmp_path, monkeypatch, capsys
):
    monkeypatch.delenv("SHERLOG_ALLOW_API", raising=False)
    code = main(command(toy_db, tmp_path))
    assert code == 2 and "SHERLOG_ALLOW_API" in capsys.readouterr().err


def test_unknown_escalation_model_fails_cleanly(toy_ctx, toy_db, tmp_path, monkeypatch, capsys):
    monkeypatch.delenv("SHERLOG_ALLOW_API", raising=False)
    code = main(command(toy_db, tmp_path, "--escalate-model", "gpt-nope"))
    assert code == 2 and "gpt-nope" in capsys.readouterr().err
