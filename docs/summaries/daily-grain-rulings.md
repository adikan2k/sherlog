# Daily grain: the rulings, fixes and deferred minors (D-080, 2026-12-02)

Copied from the plan's working ledger, in the order they were made. Each says what it costs if wrong.

## Rulings

- Setup: Ruling: work on week-5 in the main checkout, not a worktree — the plan hands over a week-5 merge, the website session sharing the folder is idle, and earlier plans ran this way — cost if wrong: commits interleave with another session's; check git log before each commit.
- Task 0: Ruling: same_scores matches rows by content (latency left out) and names rows only the newer report prints — position matching reported 20 false differences because the report gained three triage rows since week4_push_final — cost if wrong: a row duplicated or dropped in the newer report is named as extra/missing, never hidden.
- Task 0: Ruling: Task 1's fixture and tests were written while the before-run ran (no agent code touched until it was clean) — cost if wrong: none.
- Task 0: Ruling: the four-story website change (D-081, 46c8228) landed between Task 0's commits on the same branch at the owner's request — cost if wrong: the whole-branch review range includes it; point the reviewer at agent/evals.
- Task 1: Ruling: the case-file check sits in evals.build.build_case (the first place that has both the case and its config); the backtest and templates walk or draw valid starts and get no check — cost if wrong: a template drawing a Tuesday would build; its own self-check and the weekly series lookup would fail it.
- Task 1: Ruling: DatasetConfig.grain enters setup_digest (it hashes the whole config), and later tasks edit agent/corpus.py, retrieve.py, evals/simulate.py and templates/base.py, which it also hashes, so cached cases are rebuilt once, at the acceptance run — deterministic, checked by _check_labels and the score comparison — cost if wrong: an hour of rebuilding and disk for new case folders.
- Task 2: Ruling: functions with no run context (verdicts._timing_ok, claims.lead_timing_ok, report.render_report, graph._message, retrieve.search) take period=WEEKLY; every caller with a context passes ctx.period — cost if wrong: a forgotten caller behaves weekly on daily data; the reviewer should grep for calls without it.
- Task 2: Ruling: CLI run and evals.b0 pass the period too; evals/cli's own render_report is for weekly eval cases and keeps the default — cost if wrong: an 'evals run' on a daily case would print a week's end date.
- Task 3: Ruling: judge_week takes skip (baseline) apart from skip_weeks (the band's history): the scan's segment bands keep their whole history by the owner's D-044 ruling, but a daily baseline still leaves event days out — cost if wrong: segment bands on event-heavy daily data learn from event days.
- Task 3: Ruling: attribute._cells became the shared segment_cells, used by mix_within as well, so the two cannot drift; it returns None with fewer than four usable days — cost if wrong: none.
- Task 5: Ruling: the three test files the plan names are one file, tests/test_daily_events.py — they share the same small helpers — cost if wrong: none.
- Task 5: Ruling: evals/templates/config_bugs.py keeps its _weekly dashboard name and 7-day query — planted daily cases are a non-goal (spec 2) — cost if wrong: a daily planted case would need it changed.
- Task 5: Ruling: simulate._last_day moved to period.end(data_end) here rather than in Task 7, since the daily context fixture uses it — cost if wrong: none.
- Task 6: Ruling: instead of one literal per key in a test, everything a weekly run says (summary, loop system prompt, B0, report, fallback, draft prompt, labels, corpus, tool results) was recorded at cda26af in its own commit (tests/fixtures/weekly_text.txt) and is compared byte for byte — it pins the assembled text, which is what the model sees, not the pieces — cost if wrong: a weekly string no toy run reaches is pinned only by the smoke gate.
- Task 6: Ruling: tools keep one description each (the weekly one); Tool.describe(period) gives the daily wording where it differs — cost if wrong: none.
- Task 6: Ruling: the MCP server's tool-level docs (mcp_server/server.py) still say week; list_metrics now tells a daily dataset's caller it takes any day — cost if wrong: an MCP host sees weekly wording in the tool docs for a daily dataset.
- Task 6: Ruling: Task 2's report test expected 'day to day'; it now expects 'Day: <date>' — the daily wording is this task's — cost if wrong: none.
- Task 7: Ruling: choose_bands(result, budget, band_grid, scan_grid) returns the pair and the table of rates at every value (the plan's signature returned the pair only) — the spec asks for every value to be reported — cost if wrong: none.
- Task 7: Ruling: one pair per dataset, from the share of quiet periods flagged by the total's band or a segment's, in every metric and period; the smallest band that fits with some scan band wins, then the smallest such scan band; a failed data check is not counted, no band changes it — cost if wrong: the total of band, scan and checks can exceed the budget; the summary shows the checks.
- Task 7: Ruling: None (nothing fits) leaves the setting unset, which means the weekly constant; the report says nothing fitted — cost if wrong: a noisy daily dataset runs with the weekly band unless somebody reads the report.
- Task 7: Ruling: 'evals backtest --bands' added (cli.py is not in the task's file list), since the report needs a command; every choose_k command now uses the dataset's budget — cost if wrong: none, the weekly default is the same 0.10.
- Task 7: Ruling: weekly backtest rows also carry the two distances; weekly reports do not print them — cost if wrong: none.
- Task 8: Ruling: daily_cases() takes no db or config (the plan's signature did); open_case(case, db, config, dataset_dir, folder) builds one, as the cases are fixed SQL — cost if wrong: none.
- Task 8: Ruling: the mix-shift case runs on a ten-times-busier copy of the toy with a steady late share: on 20 sales a day a pure mix shift cannot clear the band, and the toy's own lateness that day was noise the agent rightly named — cost if wrong: none for the agent; the case was the defect, no agent code changed.
- Task 8: Ruling: the scripted model proposes only a wrong segment and the right kind of cause; run_b1 is asserted too, with no model at all — cost if wrong: none.
- Task 9: Ruling: Expect gained `why`; the first labels marked every planted cause unknown, so three rightly named data bugs counted as false causes; labels corrected after reading the reports and the baseline recomputed by replay at $0 — a label defect, not tuning — cost if wrong: none, the planted facts fix the labels.
- Task 9: Ruling: F-025 (the dashboard gap has no sign but is printed with one) is logged and not fixed: the same code serves weekly data, which must not change in this branch — cost if wrong: a daily dashboard report can point the wrong way.
- Task 9: Ruling: three drafts fell back to code's sentence (placeholders naming text or unlisted values); existing rule, left as is — cost if wrong: plainer text in those reports.
- Task 9: Ruling: the recording ran through agent.env.load_env in a small runner outside the repo, as pytest does not read .env — cost if wrong: none.
- Final: Ruling: the review ran while the acceptance run did, on 9b759a3; no agent code changed after it — cost if wrong: none.
- Final: Ruling: no run-time warning when a daily dataset leaves its bands unset — the spec makes the weekly constants the default; the band report now says plainly not to set anything when nothing fits — cost if wrong: a daily dataset run without its own backtest uses weekly bands silently.
- Final: Ruling: the acceptance run is not repeated after the two fixes — they touch only choose_bands, its note and tests, which no scored row uses — cost if wrong: none.
- Final: Ruling (declined): report quality, sealed cases, Task 10 docs, the website commit — out of the reviewer's scope, checked by Task 9 and this task — cost if wrong: none.
- Final: Ruling (declined): an alert inside a long event skips that event's earlier same weekdays — stands, the spec's normal is event-free — cost if wrong: such an alert is compared with older days.
- Final: Ruling (declined): no buffer in in_event_week, so the day after an event is an internal change — spec 5.5 — cost if wrong: a holiday's aftermath reads as internal; the airline calendar must carry its own dates.
- Final: Ruling (declined): the backtest knows all events, a replay only public ones — spec 5.4b accepts it — cost if wrong: the measured rate is a little optimistic.
- Final: Ruling (declined): completeness compares with unskipped weekdays on holidays — same as weekly — cost if wrong: a holiday could fail completeness if it falls under 20% of usual.
- Final: Ruling (declined): compare_weeks gives 0.0 outside the data; B0 lists the first dataset's cause ids on the toy — both as weekly — cost if wrong: none new.
- Final: Ruling (disagreed, Task 6): both pins now exist, the golden text and the literals it misses — cost if wrong: none.
- Final: Ruling (disagreed, Task 7): the chooser fails closed now; an unset band still means the weekly constant, by the spec — cost if wrong: as above.
- Task 10: Ruling: the exhaustive rulings list is kept in docs/summaries/daily-grain-rulings.md rather than only in the closing message — cost if wrong: none.

## Fixed after the final review

- Final: fixed five weekly phrases pinned by no unit test — test_the_weekly_phrases_no_recorded_run_reaches_are_the_old_ones, test_every_weekly_phrase_is_pinned_somewhere (an edited phrase is caught; literals read from 46c8228)
- Final: fixed choose_bands suggesting half an answer when no pair fits — test_a_band_that_fits_only_without_the_scan_is_not_a_choice, test_the_note_says_what_to_do_and_never_suggests_half_an_answer RED→GREEN

## Deferred minors

- Final: minor (deferred): the too-little-history sentence gives the wrong reason when fewer than four clean weekdays exist (agent/report.py:51).
- Final: minor (deferred): judge_week's inner parameter hides skip, so a segment's past days use unskipped baselines while the alert day's does not; the band was identical on the toy (agent/baseline.py:76).
- Final: minor (deferred): daily timing names the first low day anywhere in its seven days, even from an earlier event, and a claim starting on the alert day can be refused for it; follows spec 5.6; matters for late December 2022 (agent/tools.py:217).
- Final: minor (deferred): investigate and run_b1 called directly no longer refuse a weekly Tuesday.
- Final: minor (deferred): a cache-only eval with missing replies exits 0.
- Final: minor (deferred): same_scores exits 0 on extra rows and would crash on a ragged row.
- Final: minor (deferred): call_tool's KeyError handler assumes an argument (agent/tools.py:472).
- Final: minor (deferred): weekly wording on daily surfaces: backtest headers, MCP tool docs, evals/cli report; the draft prompt's data block has no daily gloss.
- Final: minor (deferred): no bounds on band_k, scan_band_k and false_alarm_budget.
