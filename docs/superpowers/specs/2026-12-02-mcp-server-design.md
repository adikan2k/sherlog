# The MCP server (design, 2026-12-02)

**Status:** approved by the owner on 2026-12-02.
**Owner's choices (2026-12-02):** add the official MCP Python SDK (`mcp`); approach A, draft only.

## Intent

Let any MCP client (Claude Desktop, Claude Code, Cursor) start a Sherlog investigation and
read the draft report, with the same agent and the same human gate. The gameplan's demo
step: in Claude, ask "why did orders drop the week of 2018-05-21?" and get the draft back.

## Goals, non-goals, anti-goals

- **Goals:** three tools over the existing graph; caller input checked strictly; real spend
  capped; one smoke test that runs a case through the server with a scripted model.
- **Non-goals:** approval or delivery through MCP; a persistent approval queue (approach C,
  later, with the Slack work); new investigation logic; HTTP transport.
- **Anti-goals:** anything that lets the calling model approve, edit, reject or deliver a
  report; any free-text input reaching the agent; any number in a reply that code did not
  compute.

## Approaches considered

- **A. Draft only (chosen).** Three tools; the investigation stops at the approval pause and
  the draft comes back marked "pending approval". Delivery stays on the CLI with a person.
- **B. A review tool.** Ruled out: the caller is a model, so it would hold the human gate.
- **C. An approval queue.** A saved pending report and a CLI command to approve it later.
  Needs a persistent checkpointer (another dependency) or a replay. Deferred to the Slack
  work (review P4).

## The design

**Where:** a new folder `mcp_server/`, as in the gameplan's layout (section 14), run with
`python -m mcp_server` over stdio. It imports from `agent/`; `agent/` never imports it.

**Dependency:** `mcp` (the official SDK), added with uv, no `[cli]` extra. The server class is
`MCPServer`; tests use the SDK's in-memory `Client`, so no subprocess.

**The tools:**

| Tool | Input | Output |
|---|---|---|
| `list_metrics` | none | per loaded dataset: its metrics (name, kind, what it counts), dimensions, and the first and last week that can be investigated |
| `investigate_alert` | `dataset`, `metric`, `week` (a Monday, YYYY-MM-DD) | `status: "pending approval"`, a `report_id`, the draft text, cause type, object, segments, owners, confidence, and a line saying how to approve it |
| `get_report` | `report_id` | the saved pending report, the same shape as above |

- **How `investigate_alert` runs:** the same graph `investigate` builds (`agent.graph.build_graph`),
  invoked once. It stops at the `approve` node's pause, and the server reads the draft from
  the pause's payload. The graph is never resumed, so `deliver` never runs: nothing reaches an
  owner's outbox and no correction case is written.
- **What is saved:** the investigation record at the pause, with `status: pending approval`,
  in `<data>/runs/mcp/<dataset>/<report_id>.json`. `get_report` reads only that folder.
- **Approving:** the reply says to run `python -m agent.cli investigate --dataset ... --metric
  ... --week ...`, which re-runs the investigation from the saved model replies (no new cost
  for the same alert) and asks a person.
- **`report_id`:** `<metric>_<week>_<n>`, numbered per alert. The model client uses run index
  0, so asking twice about the same alert costs nothing the second time.

**Input checks (caller input is untrusted, CLAUDE.md):**
- `dataset` must be one whose config folder and loaded database both exist.
- `metric` must be one of that dataset's metrics; `week` a real date, a Monday, inside the
  dataset's investigable weeks. The checks reuse the CLI's: its private `_request` becomes a
  public `check_request` in `agent/cli.py`, which the CLI calls exactly as before.
- `report_id` must match the id pattern and name a file in the server's own folder (no path
  separators, so no reading elsewhere).
- There is no free-text input. Every refusal is one plain sentence.

**Money:**
- Real calls need `SHERLOG_ALLOW_API=1` and an OpenAI key in `.env`, as for the CLI. Without
  them `investigate_alert` refuses with that message; `list_metrics` and `get_report` work.
- Each investigation is capped by `MAX_USD_PER_RUN` (default $0.15). The whole server process
  is capped by `SHERLOG_MCP_MAX_USD` (default $1.00). Once the process cap is reached,
  `investigate_alert` refuses until the server restarts.

**What the reply says about trust:** the draft's numbers are re-run by the adjudicator as
always; the reply includes the validity share and repeats that the report is a draft awaiting
a person's approval, and that the company context is simulated.

## Tests

- In-memory `Client` against a server built on the toy dataset with a scripted model:
  - `list_metrics` lists the toy metrics and their week range;
  - the smoke test: `investigate_alert` on the toy north drop returns "pending approval", the
    draft, the owners and a `report_id`; no outbox file and no correction file exist;
    `get_report` returns the same report;
  - refusals: an unknown dataset, an unknown metric, a week that is not a Monday, a week
    outside the data, a `report_id` with a path separator, a missing report;
  - with no real-API switch, `investigate_alert` refuses and spends nothing;
  - the process cap: a second investigation is refused once the cap is spent.
- The hygiene test scans `mcp_server/` too (no dataset names in code), and checks `agent/`
  never imports it.
- The CLI's own tests pass unchanged after the `check_request` rename.

## Left to the builder

Module split inside `mcp_server/`; exact reply field names; test names; the README's few lines
on how to connect Claude Desktop and Claude Code.
