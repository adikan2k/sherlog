# The MCP Server Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: superpowers:executing-plans (the owner chose inline building). Steps use checkbox (`- [ ]`) syntax.

**Goal:** three MCP tools over the existing graph that start an investigation and return the draft "pending approval", never delivering it.

**Architecture:** `mcp_server/` holds the server (`MCPServer`) and its tools. The tools call a small core module that checks inputs, runs `agent.graph.build_graph` to the approval pause, and saves the pending record. The core takes a model-client factory, so tests run it with a scripted `FakeClient`.

**Tech Stack:** Python 3.12, `mcp` 2.3.0 (`MCPServer`, the in-memory `Client`, `ToolError`), anyio's pytest plugin (already installed), LangGraph, pytest.

**Spec:** `docs/superpowers/specs/2026-12-02-mcp-server-design.md` (approved 2026-12-02). Decision: D-077.

## Global Constraints

- `agent/` never imports `mcp_server/`; no dataset name appears in `mcp_server/` code (the hygiene test enforces both).
- The graph is never resumed from the MCP side; no outbox file, no correction file.
- Unit tests never call the real API; the model is a `FakeClient`.
- Caps: `MAX_USD_PER_RUN` (default 0.15) per investigation, `SHERLOG_MCP_MAX_USD` (default 1.00) per process.
- Commits end with `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`. No push; merging needs the owner.

## Review Focus

1. A week that is not a Monday, or outside the data, is refused before any model call.
2. A `report_id` such as `../x` or `a\b` is refused, never read.
3. A budget refusal mid-run returns a refusal, not a half report.
4. The draft returned is exactly the pause payload's text (numbers from code).
5. Calling `investigate_alert` twice on the same alert gives two report ids, not an overwrite.

### Task 1: `check_request` in `agent/cli.py`
- [ ] Test: `check_request(dataset, metric, week, config_dir=None, db=None, context=None)` returns `(config, alert, db_path, context_dir)` or a message, with the same messages as today (unknown metric, not a date, not a Monday, outside the data, no database, no context). The CLI's existing tests stay green.
- [ ] Implement by moving `_request`'s body; `_request(args)` calls it.
- [ ] Full suite; commit.

### Task 2: the core (`mcp_server/core.py`)
- [ ] Tests (toy data, `FakeClient` script from `tests/test_graph.py`): `draft_report` returns status "pending approval", the draft text equal to the pause payload, owners, a `report_id`; no outbox or correction files; the pending JSON exists; two calls give two ids; a `BudgetExceeded` from the model gives a refusal; `load_report` refuses bad ids and missing reports; `list_metrics` lists metrics and the week range.
- [ ] Implement `Sherlog` (holds the data folder, the runs folder, the client factory and the process budget) with `list_metrics()`, `investigate(dataset, metric, week)`, `get_report(report_id)`; raise `Refused` (one sentence) on any refusal.
- [ ] Commit.

### Task 3: the server (`mcp_server/server.py`, `mcp_server/__main__.py`)
- [ ] Tests (in-memory `Client`, `@pytest.mark.anyio`): the three tools are listed; the smoke test runs the toy case through `investigate_alert` and `get_report`; a refusal comes back `is_error` with its sentence; with no API switch the default factory refuses and spends nothing; the process cap refuses a second investigation.
- [ ] Implement `build_server(sherlog) -> MCPServer`; `__main__` builds it with the real client factory (loads `.env`) and runs stdio.
- [ ] Commit.

### Task 4: hygiene, README, logs, review
- [ ] Hygiene test scans `mcp_server/`; `agent/` never imports it.
- [ ] README: how to connect Claude Desktop and Claude Code; what is and is not possible through MCP.
- [ ] GATES (Gate 52), BUILD_LOG, D-077 outcome; full suite, smoke gate, ruff; a fresh reviewer; commit.
