# Week 4: every ruling made during the build

Copied from the build's progress logs (which are scratch and were deleted after each piece
of work). Each line is a decision made on the owner's behalf while working without stops:
what was decided, why, and what it costs if wrong. The important ones are also in the
week-4 summary page. The owner's own decisions are in `docs/DECISIONS.md`.

## The two-day push (D-071 the lead test; D-072 C, tried and reverted)

- Task 2: one per-week test passed before its feature existed; two other tests carried the failing run — cost: none.
- Task 2: `lead_k` = 2.0 for every metric, the lowest value tested, and the grid was not extended below it after seeing the result — cost: a slightly high bar, so fewer leads pass.
- Task 3: six of eight lead tests passed before `flag_lead` existed (they check that nothing is flagged); the two that need the feature carried the failing run — cost: none.
- Task 4: a test setup set `claim_k` to 1e9 so the older claim test could not flag the segment first — cost: none.
- Task 5: the one fix allowed after the first A eval: the lead test ignores the share move (dev-106). Chosen after seeing that case, so the dev result is optimistic — cost: a real lead visible only as a share move is missed.
- Task 5: the false-alarm pass rule was counted as the sum of each case's wrong fraction (agent 4.0 against B1+'s 3 plus 1), as D-064's identical rule was counted in week 3 — cost: A stays on where the plan's literal wording would have switched it off.
- Task 6: one test's failing run was not watched — cost: none.
- Task 7: C was reverted in full without running its one allowed fix, because neither candidate fix could pass the rule — cost: a passing variant of C goes untried before the freeze; logged for after it.
- Task 7: no eval after the revert; the code was byte-identical to A (checked with git diff) — cost: none.
- Final: a lead with no low day in the week passes the timing check (the timing tool can rule a lead out, never in) — cost: a lead on a rising metric is never timed.
- Final: another hypothesis on the same segment can be supported through the lead's flag, as the spec says — cost: an external-event hypothesis can use the business lead's lower bar.
- Final: the per-week calibration caveat is a documentation change, not a code change — cost: more red-herring false alarms on held-out than dev showed.
- Final: "D-071's case list is wrong" regraded from minor to important and fixed — cost: none.

## The freeze and the held-out run (D-073, D-074, D-075; F-022, F-023)

- Held-out size: a third of each dev template, at least one each (40 cases) — cost: an interval of about ±0.11 rather than ±0.07 with as many cases as dev.
- "Never on a dev week" proved impossible on Olist (dev uses 21 of orders' 25 usable weeks): narrowed to "never a copy of a dev case's template, metric, week and planted change", as D-073's revisit line allowed — cost: held-out cases share weeks with dev cases, so they test tuning to the dev cases, not the dev weeks.
- The redraw budget went from 40 to 100 after a hard template ran out of tries; draws are fixed by seed, so no dev case changed — cost: none.
- The first held-out report was committed unopened and stays the result of record; the error-kind columns came from re-scoring the saved replies ($0.00, every shared number identical) — cost: none.
- The cascade row ran on held-out after the other rows were seen, so it is labelled an add-on, not blind — cost: none, if every mention keeps that label.

## The second dataset (D-076; F-024)

- Task 3: two tests passed before their config existed (a guard, and a comparison of two empty lists); the dashboard test was then watched failing once metrics existed — cost: none.
- Task 5: the views' invoice key was renamed to the raw table's `InvoiceNo`, because planted cases delete from the raw table by that name — cost: none.
- Task 5: the shake-out plan has 12 cases, one per template; the plan's "10" was a miscount — cost: none.
- Task 6: `claim_k` set off for revenue and the cancellation rate although the backtest printed 4.5, by D-064's stop rule exactly as on Olist's late rate — cost: revenue's claim test stays off.
- Task 9: an unpushed commit was amended to take out a review file that `git add docs` had picked up; the file is still on disk — cost: none.
- Final: three of the reviewer's "minor" wording findings regraded to important, each being a false or misleading statement in the record — cost: none.
- Final: the per-case figures the reviewer could not check (it was barred from the sealed files) were measured from run files and the raw data — cost: a wrong number in F-024's case account.

## The MCP server (D-077)

- The plan said a run that hits its budget would be refused; the agent actually finishes with a code-written draft, so the server returns that, still pending approval, and says so — cost: none.
- The hygiene check against resuming the graph was narrowed twice (it matched "resumed" in a docstring, then the server's own method name); each check was proved on a canary — cost: none.
- Final: two of the reviewer's minor items regraded to important (a failed run left a stub file and an unreadable error; the note claimed re-runs when nothing was cited) and fixed test-first — cost: none.

## Deferred minors (all logged in their decisions)

- D-071: stale "claim_stat" wording, a mislabelled report column, an unreachable guard, the put-back's metric version, and C's revert sitting inside a docs commit — the wording ones were fixed at the freeze.
- D-076: `line_id` relies on DuckDB keeping insertion order; a config comment about postage; `--crash-only` accepted on the sealed split; the eval report's footnotes are not split-aware.
- D-077: two server processes could pick the same report id; concurrent calls can overshoot the cap slightly; the report-id pattern is not ASCII-only; some refusals carry CLI wording; some hosts may time out a one-minute call.
