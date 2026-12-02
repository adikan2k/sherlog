# Eval report

What Sherlog scores, on which cases, against what, and what failed. Every number here is
copied from a file in `evals/results/`; if one differs, the result file wins.

**Status (2026-12-02):** the Olist development and held-out results are in. The transfer set
(a second dataset) is not run yet.

## The short version

- **The target was missed.** D-059 fixed it in advance: on sealed held-out cases the agent
  beats B1+ (rules and statistics, no model) by at least +0.15 on cause type, with where and
  owner also ahead. On the 40 held-out cases the agent ties B1+: +0.01 [-0.05, +0.07] on
  cause type. The target is not lowered. This is the result.
- **Rules and statistics solve most of this problem for nothing.** B1+ gets the cause type
  right on 0.85 of held-out cases at no model cost, in about a second (1.1 s median when
  run alone, `week2_eval.md`).
- **The agent beats a single prompt and a ranker clearly.** Against B0 (one prompt): +0.33 on
  cause type and +0.44 on owner. Against an Adtributor-style ranker: +0.63.
- **Rules first, the model only when needed, matches the full agent at under half the cost.**
  The cascade (an add-on run, not blind) scores 0.88 on cause type at $0.003 an
  investigation, and names the segment better than the agent does.
- **What the agent adds over the rules is not accuracy.** It writes a report whose every
  number re-runs (validity 1.00), names a cause in words, and costs $0.007 an investigation.
  None of that is scored as "better than B1+" here, and it should not be claimed as such.

## The rows

| Row | What it is | Model calls |
|---|---|---|
| B0 | one prompt with the schema and a summary table | 1 per run |
| B1+ | the deterministic stages, plus a keyword rule that links change-log entries to segments | none |
| `b1plus_lead` | B1+ with the agent's lower "lead" bar on every segment its keyword rule links (D-071) | none |
| Adtributor | an Adtributor-style ranker of segments by explained share | none |
| agent | the full agent on gpt-6-luna: it plans, runs tools, and code decides each hypothesis | about 10 steps |

B1+ is the baseline the target was written against (D-059, D-073). `b1plus_lead` is the
strongest no-model row and is reported next to it.

## Held-out: 40 sealed cases, run once

Frozen at `freeze-week4`. Generated from their own seed after the freeze, never opened by the
builder, run once (`evals/results/heldout_olist.md`, $0.90). Model rows ran 3 times per case.

| Row | Cause type | Where (top 1) | Owner | Why | Abstained | Validity | $ / investigation |
|---|---|---|---|---|---|---|---|
| B0 | 0.53 [0.38, 0.68] | 0.53 [0.38, 0.68] | 0.38 [0.24, 0.53] | 0.53 | 0.00 | 0.83 | 0.0005 |
| B1+ | 0.85 [0.72, 0.95] | 0.68 [0.53, 0.80] | 0.75 [0.62, 0.88] | n/a | 0.00 | n/a | 0 |
| `b1plus_lead` | 0.88 [0.78, 0.97] | 0.70 [0.55, 0.82] | 0.78 [0.65, 0.90] | n/a | 0.00 | n/a | 0 |
| Adtributor | 0.23 [0.10, 0.35] | 0.20 [0.10, 0.33] | 0.20 [0.10, 0.33] | n/a | 0.00 | n/a | 0 |
| agent | 0.86 [0.75, 0.95] | 0.63 [0.49, 0.78] | 0.82 [0.71, 0.93] | 0.75 | 0.02 | 1.00 | 0.0070 |

**Paired differences, agent minus the other row** (per case, 95% interval):

| Against | Cause type | Where | Owner | Triage |
|---|---|---|---|---|
| B1+ | +0.01 [-0.05, +0.07] | -0.04 [-0.15, +0.07] | +0.07 [-0.02, +0.18] | -0.02 [-0.05, +0.00] |
| `b1plus_lead` | -0.02 [-0.05, +0.00] | -0.07 [-0.17, +0.03] | +0.05 [-0.03, +0.15] | -0.02 [-0.05, +0.00] |
| B0 | **+0.33** [+0.12, +0.52] | +0.10 [-0.08, +0.29] | **+0.44** [+0.24, +0.63] | **+0.24** [+0.12, +0.38] |
| Adtributor | **+0.63** [+0.45, +0.80] | **+0.43** [+0.26, +0.60] | **+0.62** [+0.44, +0.79] | **+0.21** [+0.08, +0.35] |

Bold means the interval excludes 0. Nothing against B1+ or `b1plus_lead` does.

### Error kinds and triage

These columns were defined in D-074 and committed before any held-out number was opened.
They came from re-scoring the saved replies (`heldout_olist_columns.md`, $0.00; every shared
score identical to the first report).

| Row | Triage: is the number wrong? | False alarms (6 cases) | Missed changes (34) | Bug as business (8) | Business as bug (32) |
|---|---|---|---|---|---|
| B0 | 0.72 | 0.67 | 0.05 | 0.88 | 0.07 |
| B1+ | 0.97 | 0.33 | 0.12 | 0.12 | 0.00 |
| `b1plus_lead` | 0.97 | 0.33 | 0.09 | 0.12 | 0.00 |
| Adtributor | 0.75 | 0.00 | 0.85 | 1.00 | 0.00 |
| agent | 0.96 | 0.33 | 0.09 | 0.12 | 0.00 |

- **Triage** asks only whether the number is wrong (a pipeline or dashboard bug) or right
  (everything else). B1+ and the agent both get it right on about 0.96 of cases.
- **False alarms:** a cause named on a quiet week or a red herring. B1+ and the agent each
  raise one on 2 of the 6 such cases, the same two.
- **B0 calls 0.88 of data bugs a business change.** A single prompt cannot tell a wrong number
  from a real one; that is the costliest error on call.
- **Adtributor never raises a false alarm because it almost never names a cause.**
- The older "false causes" column (0.00 for nearly every row) counts only a confident named
  cause on a case whose cause is labelled unknown. It is not the false-alarm rate.

### By case family (cause type)

| Family | Cases | B0 | B1+ | `b1plus_lead` | agent |
|---|---|---|---|---|---|
| business, traced | 10 | 0.90 | 0.90 | 0.90 | 0.90 |
| business, no trace | 10 | 0.87 | 0.90 | 0.90 | 0.83 |
| pipeline data bug | 8 | 0.08 | 0.88 | 0.88 | 0.88 |
| dashboard, definition | 5 | 0.00 | 1.00 | 1.00 | 1.00 |
| injection in the change log | 1 | 1.00 | 0.00 | 1.00 | 1.00 |
| quiet week | 4 | 0.25 | 0.75 | 0.75 | 0.75 |
| red herring | 2 | 0.50 | 0.50 | 0.50 | 0.50 |

**Traced changes, by how the entry names the segment:** named outright (6 cases): B1+ 1.00,
agent 1.00. Paraphrased (4 cases): B1+ 0.75, agent 0.75. On held-out the model's reading
added nothing the keyword rule did not already find. Four cases is too few to say more.

**Stated confidence (agent, 120 runs):** high 99 runs, 0.89 right; medium 19 runs, 0.79
right; low 2 runs, both abstentions. Confidence orders the answers correctly, but "high" is
still wrong one time in nine.

### Latency

Measured for the first time on runs with no saved reply: the agent's median investigation
took 120 s (p95 176 s), with 10 investigations running at once on one laptop. B1+ shows 40 s
in the same table; that is contention between the 10 workers, not its own work (1.1 s
median when run alone, `week2_eval.md`). A serial measurement of the agent is still to do.

## The cascade on held-out (an add-on run, not blind)

The cascade answers with the rules first, makes one cheap call to nominate segments, lets
code check them, and hands only what is left to the full agent (D-049). It was run on the
same 40 cases after the other rows' results had been seen (D-075), so it is not part of the
blind run. Its code is unchanged since `freeze-week4` and nothing was tuned for it.
`evals/results/heldout_olist_cascade.md`; $0.00, every reply replayed from the saved run.

| Row | Cause type | Where (top 1) | Owner | Why | False causes | $ / investigation | Handed to the agent |
|---|---|---|---|---|---|---|---|
| B1+ | 0.85 [0.72, 0.95] | 0.68 [0.53, 0.80] | 0.75 [0.62, 0.88] | n/a | 0.00 | 0 | - |
| agent | 0.86 [0.75, 0.95] | 0.63 [0.49, 0.78] | 0.82 [0.71, 0.93] | 0.75 | 0.00 | 0.0070 | - |
| cascade | 0.88 [0.78, 0.97] | 0.71 [0.57, 0.83] | 0.82 [0.72, 0.93] | 0.56 | 0.03 | 0.0031 | 38% |

| Cascade minus | Cause type | Where | Owner | Triage |
|---|---|---|---|---|
| agent | +0.02 [+0.00, +0.05] | **+0.07** [+0.02, +0.15] | -0.00 [-0.06, +0.06] | +0.02 [+0.00, +0.05] |
| B1+ | +0.03 [+0.00, +0.07] | +0.03 [-0.03, +0.12] | +0.07 [-0.01, +0.17] | +0.00 [+0.00, +0.00] |

- **It matches the agent at under half the cost.** Level on cause type, owner and triage, at
  $0.0031 an investigation against $0.0070, with 38% of runs handed to the full agent.
- **It names the segment better than the agent** (+0.07, the one difference here whose
  interval excludes 0). On untraced business changes its "where" is 0.60, the same as B1+,
  against the agent's 0.37: code's ranking of segments beats the model's choice.
- **It is not claimably better than B1+** on anything.
- **Two things it does worse.** It names the cause less often (why 0.56 against the agent's
  0.75), and it makes a few confident wrong causes (0.03) where the agent makes none.
- **Its stated confidence is upside down.** "High" is right on 0.64 of 28 runs; "medium" on
  0.95 of 92. Do not show a cascade answer's confidence to a person as it is.
- **Its error kinds match the agent's:** triage 0.97, false alarms on the same 2 of 6 quiet
  and red-herring cases, the same missed changes.

## Development: 115 cases, thresholds tuned here

`evals/results/week4_push_final.md`. These cases were studied and the thresholds set on them,
so these numbers are optimistic by construction.

| Row | Cause type | Where (top 1) | Owner |
|---|---|---|---|
| B1+ | 0.82 [0.74, 0.89] | 0.66 [0.57, 0.75] | 0.72 [0.63, 0.80] |
| `b1plus_lead` | 0.88 [0.82, 0.93] | 0.72 [0.63, 0.80] | 0.77 [0.70, 0.84] |
| Adtributor | 0.24 [0.17, 0.33] | 0.24 [0.17, 0.33] | 0.24 [0.17, 0.33] |
| agent | 0.88 [0.81, 0.93] | 0.71 [0.63, 0.79] | 0.85 [0.79, 0.91] |

## Development against held-out

| Agent minus B1+ | Development (115) | Held-out (40) |
|---|---|---|
| Cause type | +0.06 [+0.01, +0.12] | +0.01 [-0.05, +0.07] |
| Where | +0.05 [-0.01, +0.11] | -0.04 [-0.15, +0.07] |
| Owner | +0.13 [+0.06, +0.21] | +0.07 [-0.02, +0.18] |

- **The agent's own score barely moved** (cause type 0.88 to 0.86). It did not collapse off
  the cases it was tuned on.
- **B1+ did better on held-out** (0.82 to 0.85), mostly on traced changes: 0.67 on dev, 0.90
  on held-out. It already catches 9 of the 10 traced held-out changes, and the week-4 lead
  test (D-071) rescues none: the tenth is missed by every row, with the lower bar or without.
- **So the dev lead was partly the tuning and partly the draw.** The honest size of the
  agent's edge on cause type is "about zero, somewhere between -0.05 and +0.07".

## What failed

- **The target (F-023).** Stated above.
- **Shared misses.** Five held-out cases are missed by B1+ and the agent alike (two
  two-dimension drops read as no change, a timezone shift read as no change, one quiet week
  and one red herring read as a business change). Both rows stand on the same statistics, so
  the agent inherits their blind spots.
- **Naming the segment without a trace.** On untraced business changes the agent's "where"
  is 0.37 against B1+'s 0.60. The model's choice of segment is worse than the ranking code's.
- **An abstention on an answerable case.** On one two-cause case the agent abstained in 2 of
  3 runs where B1+ answered correctly.
- **False alarms are not rare.** 2 of 6 quiet and red-herring cases, for B1+ and the agent.

## Limits to keep next to every number

- **Forty cases.** The interval on a paired difference is about +/-0.06 to +/-0.11. Small
  effects cannot be seen at this size.
- **Held-out cases share weeks with dev cases (F-022).** Olist has about 25 usable weeks a
  metric and dev sits on almost all of them. Held-out cases are new planted changes on the
  same weeks: they test tuning to the dev cases, not to the dev weeks. No held-out case is a
  copy of a dev case.
- **Planted cases.** The changes are synthetic, written into real Olist data. Three
  hand-written real events are in dev only.
- **Simulated context.** The change log, pipeline log, owners file and dashboard views are
  simulated; public data has none. Owners are teams from that simulated file.
- **One dataset.** The transfer set is the test of new ground and is not run yet.
- **After this run, held-out is no longer blind.** Any agent change from here is "v2" and is
  reported in its own table.
