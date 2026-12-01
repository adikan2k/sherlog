# Week 3: every ruling made during the build

Copied from the build's progress log (which is scratch and gets deleted). Each line is a
decision made on the owner's behalf while working without stops: what was decided, why,
and what it costs if wrong. The important ones are also in the week-3 summary page.

## Rulings

- T4 "something happened" gate -> T6 cascade: the plan names no function. Ruling: T4 exports `something_happened(inv, pairs) -> bool` from agent/verdicts.py and T6 uses it — one gate, one place — cost: none.
- Task 1: Ruling: no toy-wide events file (it would move every existing toy test's band); calendar tests write their own events into a context dir — cost: none.
- Task 1: Ruling: test_band_leaves_event_weeks_out asserts the mechanism (event weeks leave the history), not a narrower band — a median/MAD band barely moves when a minority of weeks is dropped, and at least 12 of 20 must stay — cost: none; it is a finding about F-001's fix.
- Task 1: Ruling: evals/backtest.py now passes the calendar (it called judge_week directly); BacktestRow.band_excluded added with test_backtest_uses_the_calendar — cost: none.
- Task 1: Ruling: the calendar applies to the total's band only (owner's call after the gate failed; D-044 amended) — cost: B1+'s clean false alarms rise one week in revenue 2017 and delivery days 2018.
- Task 2: Ruling: `contribution(m, seg_now, seg_base, total_now, total_base)` takes the total's current value too, and the ratio form is (seg num now / total den now − seg median num / total median den) / total baseline rate — it sums exactly to the total's relative change, so it covers mix and within without adtributor.ratio_parts — cost: none.
- Task 2: Ruling: the contribution history leaves event weeks out as DESIGN-WEEK3 3.2 says, even though the owner's call took the calendar off segment *bands* — the contribution test is calibrated on clean data with that history, so its false-alarm rate is measured either way — cost: none.
- Task 2: Ruling: "within 10%" is applied per backtest period (every period must be ≤10%), the conservative reading of D-045 — cost: revenue's test is off because 2017's growth period never fits.
- Task 2: Ruling: test_contribution_k... expected 5.0 not 6.0 — my arithmetic (10% is within budget) — cost: none.
- Task 2: Ruling: the thresholds moved from a code table to each metric's `contrib_k` in semantic/olist/metrics.yaml — the hygiene test forbids dataset names in agent code, and the second dataset must be config-only — cost: none. (The first Task-2 commit went in with that test failing; the second commit fixes it.)
- Task 3: Ruling: the echo test expects "explains_part", not "does_not_explain" — on the toy north drop web holds 60% of the removed rows, so restoring web closes more than half the gap; the cause and its echo differ by degree (explains vs explains part), which Task 4/5 must use when ranking pairs — cost: an echo can be "supported" as part of a cause.
- Task 3: Ruling: added test_cannot_run_with_too_little_history and test_put_it_back_refuses_an_unknown_dimension beyond the brief; zero-denominator is tested on the pure `restored_total` — cost: none.
- Task 3: Ruling: restore uses the alert week's definition for all 5 weeks of its query (D-046 revisit) — cost: a definition change inside the baseline weeks makes the restore slightly off; definition cases are not business cases.
- Task 4: Ruling: D-047 was written after the code, not before (the project's "decision first" order) — I went straight to implementation from the plan's interface block — cost: none to the code; the record shows the slip.
- Task 4: Ruling: `ToolCall.phase` ("loop"/"verify") and `call_tool(..., phase=)` instead of `step="verify"` (ToolCall.step is an int) — cost: none.
- Task 4: Ruling: verify also runs `timing` on a hypothesis's first pair when it claims `starts_on` (the plan's required list omitted it, so the timing rule could never apply) — cost: one more call per such hypothesis.
- Task 4: Ruling: shared test builders moved to tests/agent_steps.py (step, hyp, proposed); old tests moved to rule_out/verify; test_rerun_matches and test_tampered_evidence_drops_support now expect the verify step's evidence too — cost: none.
- Task 4: Ruling: the answer prefers full explanations, then the smallest coverage (RestoreResult.share) — found because a hypothesis naming both toy channels covers the whole shop and "explains" trivially; added test_restore_records_how_much_of_the_total_the_pairs_cover — cost: when two real causes each fully explain, the smaller one wins alone.
- Task 5: Ruling: an internal change and an external event share one precedence rank (they differ only by the calendar) — cost: none.
- Task 5: Ruling: external-event answers name no segments (draft and B1+), matching the broad-event scoring rule planned for Task 12 — cost: an external event that does have a geographic pattern (the strike outside SP) is reported without it.
- Task 5: Ruling: added test_a_data_bug_and_its_echo_are_one_cause and test_no_event_means_internal beyond the brief — cost: none.
- Task 6: Ruling: the cascade lives in evals/cascade.py, not agent/cascade.py — it needs evals.b0, and agent code may not import evals (week-2 Task 10 ruling) — cost: none.
- Task 6: Ruling: the cascade's direct answers use the draft's code-written fallback text and confidence "medium", and skip the approval pause (eval row only; D-049 says so) — cost: a production cascade would need the approve/deliver nodes.
- Task 6: Ruling: added test_cascade_row_in_the_runner beyond the brief — cost: none.
- Task 7: Ruling: the summary also lists contribution-flagged segments beyond the top 5 (they would otherwise be invisible to the model) — cost: a longer summary when many segments flag.
- Task 8: Ruling: the smoke run (strike week) exposed F-009 — a big segment of a broad drop "explained" it — so before the checkpoint eval: "explains" now needs the rest of the total to be normal (D-046 amended, three tests), hypotheses cap at 3 pairs, and an external event routes to the metric's owner in B1+ and the agent (two tests). Re-run smoke: external_event — cost: one extra smoke run (cached, under a cent).
- Task 8b: Ruling: the fix day covered the largest failure (F-011: the model's list decided what got tested) and also F-010 (a 5-line bug: one data bug in three tables counted as three causes) — both abstention causes, one decision D-050 — cost: the plan says "the largest failure"; one extra small fix rode along.
- Task 8b: Ruling: removed test_two_tables_still_lower_confidence (it pinned D-048's rule that D-050 replaces) and changed test_budget_out_at_the_start_still_delivers (with no model, code's hypotheses now answer) — cost: none, both are the intended behaviour change.
- After Task 8: Ruling: the plan names D-050..D-054 for Tasks 9-14, but D-050 (fix day), D-051 (tried and undone) and D-052 (rounding) are taken — later tasks take the next free numbers in order (corpus D-053, FTS5 D-054, retrieval eval D-055, cases D-056, CI gate D-057) — cost if wrong: cross-references in the plan read off by three.
- After the model comparison: Ruling: the step-limit escalation (D-053), the F-014 fix (D-054), the corpus (D-055), retrieval (D-056) and the share-shift test (D-057) took the numbers in the order built; the rest of phase 2 takes the next free ones in order (the claim test, then the retrieval eval, the cases, B2, the CI gate) — cost if wrong: the plan's decision numbers read off; the DECISIONS file is the record.
- Task 9: Ruling: definitions are generated from the dataset config (definition_docs), not written as files — a planted v2 starts on each case's own week, which a fixed file cannot know; generated definitions cannot drift from the code — cost if wrong: Task 10 must index definition_docs(config) alongside load_corpus(folder), and "25–35 files" becomes 25 files + 4 generated.
- Task 9: Ruling: test names adjusted — test_simulated_flag_matches_kind also checks table notes are real and incidents say "simulated" first; extra tests for the loader's refusals (missing field, broken YAML, no front matter), one note per table, one doc per event — cost if wrong: none.
- Task 10: Ruling: OR between quoted words instead of the brief's space (implicit AND) — AND returns nothing when any word is absent, and recall is what Task 11 measures — cost if wrong: noisier top-5 on long queries; the retrieval eval will show it.
- Task 10: Ruling: documents from after the alert week are hidden, not returned flagged — a flag would still leak hindsight — cost if wrong: none for the cases; a future-dated doc can never help.
- Task 10: Ruling: materialise copies the patched config before build_context, and build_context takes index_config — build_context alone sees only the base config — cost if wrong: none; every case rebuilds once (digest changed).
- Task 10: Ruling: test_fts_syntax_in_queries_is_escaped uses queries with words; the word-less ones ('"', '-') moved to test_empty_query_is_refused — they have no words, so the empty-query rule applies — cost if wrong: none.
- Re-plan (2026-11-30): Ruling: the owner set a target (D-059); the remaining work follows the plan's Re-plan section (R1 to R8), and Tasks 11 to 15 keep their content and move to R6 and R8 — the original Task 12 case mix is superseded by D-059's mix — cost if wrong: several days moved from week-5 polish.
- R2-R5: Ruling: D-060 (parallel evals) added before R2 — a 100-case eval one run at a time takes about five hours — cost if wrong: none; tested identical to serial.
- R4: Ruling: MAX_REDRAWS 20 -> 40 — two-dimension cells rarely move the total 10%; no existing case changes — cost if wrong: none.
- R4: Ruling: technical change-log entries kept as committed (--business-only) — regenerating from the seed changes 17 of 80 because the config grew — cost if wrong: none.
- R5: Ruling: claim_k assumes correct reading, not D-059's worst case — worst case needs 4.0 to 7.5, which is no lower bar; misreading measured by quiet weeks and red herrings — cost if wrong: agent false alarms (visible in the eval).
- R6: Ruling: Task 11's embeddings comparison deferred to week 4 (D-068) — keyword recall@5 is 0.94 — cost if wrong: two queries.
- R6: Ruling: three real-event cases dropped and doc-injection and calendar-internal cases not built (D-069) — data does not show them / needs generator work — cost if wrong: thinner trap coverage.
- R6: Ruling: test_retrieval_eval written with the module, not watched failing first — cost if wrong: the tests may not catch a broken metric (they do assert known values).
- R8: Ruling: the R5 eval was stopped half-way and folded into the final eval — causes.yaml changed mid-run (a prompt confound) — cost if wrong: none; the final eval covers it.
- R8: Ruling: final eval rows b0, b1plus, adtributor, agent, b2 (not ablation, cascade) — time; both were measured at the checkpoint — cost if wrong: no week-3 number for them.
- R8: Ruling: B2 dropped from tonight's final eval (owner's call, 2026-12-01 02:15) — with 10 workers runs took 3-4 minutes and the full eval would end near 07:00 — cost if wrong: no B2 number this week; it runs in week 4.
- R9: Ruling: D-064's one fix is D-070 (the timing rule reads a cited entry's date as an announcement), the owner's go-ahead 2026-12-01 04:25 ('Yes, fix and re-run') — the 2-day rule threw away 19 abstained runs of correctly read traces — cost if wrong: a lagged low day it did not cause supports a cause; the held-out cases will show it.

## Deferred minors (from the final review)

- Final: minor (deferred): M3 red-herring verify does not check the named segment stayed below claim_k.
- Final: minor (deferred): M4 a claim flag needs no SCAN_MIN_IMPACT; revenue's claim_k equals the band k, so for revenue the lower bar mostly drops the impact floor — worth a DECISIONS line.
- Final: minor (deferred): M5 backtest plateau periods have 12 weeks, so 10% means one week; report counts beside rates.
- Final: minor (deferred): M6 links.py compares folded and raw spans; NFKD can shift lengths for ligatures.
