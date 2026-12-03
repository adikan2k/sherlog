"""Rules about the code itself, checked as tests."""

import re

import yaml

from agent.paths import repo_root


def test_no_dataset_names_in_code():
    """No real table or file name may appear in agent/, evals/, mcp_server/ or replay/ code.
    They belong in YAML."""
    banned = set()
    for dataset in ("olist", "online_retail", "airline"):  # every real dataset (D-076, D-082)
        path = repo_root() / "semantic" / dataset / "dataset.yaml"
        cfg = yaml.safe_load(path.read_text(encoding="utf-8"))
        banned |= {dataset} | set(cfg["tables"]) | {t["file"] for t in cfg["tables"].values()}
    assert {"olist", "orders", "online_retail", "invoice_lines", "airline", "ontime"} <= banned
    sources = [
        *(repo_root() / "agent").rglob("*.py"),
        *(repo_root() / "evals").rglob("*.py"),
        *(repo_root() / "mcp_server").rglob("*.py"),  # D-077
        *(repo_root() / "replay").rglob("*.py"),  # D-082
    ]
    assert sources
    for py in sources:
        words = set(re.findall(r"[A-Za-z_][A-Za-z0-9_.]*", py.read_text(encoding="utf-8")))
        assert not (banned & words), f"{py} names {banned & words}"


def test_agent_never_imports_evals():
    """The agent must never see a case's labels, so agent/ code may not import evals/."""
    for py in (repo_root() / "agent").rglob("*.py"):
        text = py.read_text(encoding="utf-8")
        assert not re.search(r"^\s*(from|import)\s+evals\b", text, re.MULTILINE), py


def test_agent_never_imports_the_mcp_server():
    """The server wraps the agent (D-077); the agent must not depend on its wrapper."""
    for py in (repo_root() / "agent").rglob("*.py"):
        text = py.read_text(encoding="utf-8")
        assert not re.search(r"^\s*(from|import)\s+mcp_server\b", text, re.MULTILINE), py


def test_the_mcp_server_never_approves_or_delivers():
    """The graph is run to its pause and never resumed from the MCP side (D-077)."""
    for py in (repo_root() / "mcp_server").rglob("*.py"):
        text = py.read_text(encoding="utf-8")
        assert not re.search(r"Command\(\s*resume", text), py  # how the graph is resumed
        assert not re.search(r"\bimport\b[^\n]*\bCommand\b", text), py
        # agent.graph.investigate resumes the graph after asking for approval
        assert not re.search(r"from agent\.graph import[^\n]*\binvestigate\b", text), py


def test_the_replay_never_approves_or_delivers():
    """The replay runs the graph to its pause and never resumes it (D-082, spec 5.8)."""
    for py in (repo_root() / "replay").rglob("*.py"):
        text = py.read_text(encoding="utf-8")
        assert not re.search(r"Command\(\s*resume", text), py
        assert not re.search(r"\bimport\b[^\n]*\bCommand\b", text), py
        assert not re.search(r"from agent\.graph import[^\n]*\binvestigate\b", text), py


def test_no_code_reads_the_system_clock():
    """The replay's clock is the only "today" (D-082, spec 5.4): no code under agent/, evals/
    or replay/ reads the computer's date or time of day."""
    banned = re.compile(
        r"date\.today|datetime\.now|datetime\.utcnow|datetime\.today"
        r"|time\.time\(|time\.localtime|time\.gmtime"
    )
    for folder in ("agent", "evals", "replay"):
        for py in (repo_root() / folder).rglob("*.py"):
            assert not banned.search(py.read_text(encoding="utf-8")), py
