"""Rules about the code itself, checked as tests."""

import re

import yaml

from agent.paths import repo_root


def test_no_dataset_names_in_code():
    """No real table or file name may appear in agent/ or evals/ code. They belong in YAML."""
    cfg = yaml.safe_load((repo_root() / "semantic" / "olist" / "dataset.yaml").read_text())
    banned = {"olist"} | set(cfg["tables"]) | {t["file"] for t in cfg["tables"].values()}
    sources = [*(repo_root() / "agent").rglob("*.py"), *(repo_root() / "evals").rglob("*.py")]
    assert sources
    for py in sources:
        words = set(re.findall(r"[A-Za-z_][A-Za-z0-9_.]*", py.read_text(encoding="utf-8")))
        assert not (banned & words), f"{py} names {banned & words}"


def test_agent_never_imports_evals():
    """The agent must never see a case's labels, so agent/ code may not import evals/."""
    for py in (repo_root() / "agent").rglob("*.py"):
        text = py.read_text(encoding="utf-8")
        assert not re.search(r"^\s*(from|import)\s+evals\b", text, re.MULTILINE), py
