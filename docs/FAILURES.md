# FAILURES.md

Every real failure goes here. This file is the answer to "what went wrong?"

## Template

### F-000 Short name
- **Date:**
- **What broke:**
- **How it was found:** (which case, which metric, which trace)
- **Root cause:**
- **Fix:**
- **Before / after:** (numbers from the eval run)
- **What it taught me:**

### F-001 The noise band is calendar-blind
- **Date:** 2026-11-29 (Week 1, Tasks 4, 10 and 11)
- **What broke:** the band learns real events as normal swing, and compares the weeks after an event with a baseline that still contains it.
  - It misses the late-rate jump after the truckers' strike (12.8% against 5.7%, more than tripled) because the 20 weeks before hold the March 2018 crisis. The band there is ±24 points.
  - It flags the rebound after an event as a move: revenue after the World Cup (+38%, +45%), the late rate after Christmas (−6, −10 and −9 points). Those are 2 of 16 and 3 of 16 ordinary 2018 weeks, so 12.5% and 18.8% "false alarms", above the 10% trigger.
  - A planted São Paulo drop on 2018-08-06 was missed (−13.8% against a ±57% band) because the strike and the World Cup sit in its history.
- **How it was found:** the first real baseline runs (Task 4), the first day-3 attempt (Task 10), and the clean-data backtest and real-event check (Task 11). Tables in `evals/results/backtest_olist.md` and `evals/results/events_olist.md`.
- **Root cause:** the baseline (median of 4 weeks) and the history (20 weeks) treat every week alike. Medians resist one odd week, not an episode of several, and not a baseline window that holds a holiday.
- **Fix:** none in Week 1. The band's constants are frozen (D-013, D-023), and a trend adjustment would not help because trend is not the cause. Proposed for week 3, when the event calendar exists: leave known event weeks out of both the baseline and the history. That is a design change for the owner to approve.
- **Before / after:** before, 2018 false alarms are revenue 12.5% and late rate 18.8%; the strike late-rate week is missed. After: to be measured.
- **What it taught me:** a robust statistic is robust to outliers, not to episodes. And a backtest of false alarms says nothing about misses; the real-event check is what showed the miss.

### F-002 A believable mix shift is invisible on Olist's weekly late rate
- **Date:** 2026-11-29 (Week 1, Task 13)
- **What broke:** the mix-shift trap cannot be planted at a believable size and still be "meant to be found". To be findable, a case must move the rate outside its normal band. Removing **90%** of every below-average state's deliveries in a week, which is most of the business, moves the late rate by +1.0, +1.9, +3.7, +3.1 and +6.7 points in five calm weeks. The bands there are ±2.6–4.3, ±3.8, ±3.2, ±7.2–8.2 and ±17–20 points; only one week clears.
- **How it was found:** a feasibility check before writing the Olist mix-shift draw (Task 13).
- **Root cause:** the weekly late rate swings a few points on its own (F-001), and the states differ by only a few points from each other, so reweighting them cannot beat the swing.
- **Fix:** D-025 changed what makes a case valid. A mix shift now only needs to move the overall rate more than 0.5 points while each planted segment's own rate holds within 0.5 points. B1's band need not notice. Three mix-shift cases are in the development set, and B1 is expected to miss most of them, which is the honest result.
- **Before / after:** before, 0 of 3 mix-shift cases could be generated; after, 3 of 3 (11 redraws at most).
- **What it taught me:** check that a trap can actually be planted before building the case set around it.

**F-001 update (Task 15, first B1 score).** All eight B1 misses on the first 15
cases are this failure: three segment drops, two two-dimension drops and three
mix shifts, each material (at least a 10% move, or 0.5 points for a mix shift),
each called "no real change" by the band. Before: 7 of 15. After: to be measured
once a fix is approved.

### F-003 The first case set had labels no detector could see
- **Date:** 2026-11-29 (found by the final whole-branch review)
- **What broke:** D-025 measured a planted change against the untouched copy of the same week. A detector only sees the week against its own recent past. dev-001 was labelled a business change though its week was only 2.9% off its baseline (dev-006 −1.6%, dev-007 +3.0%). The two "nothing happened" controls, and every eligible week, were still chosen by B1's own band, so B1's 2/2 on controls was guaranteed.
- **How it was found:** the final review read the generator against the scoreboard and measured the built cases.
- **Root cause:** I fixed the "detector picks its exam" problem for planted cases (D-025) but not for the controls, and chose a materiality measure nobody could observe.
- **Fix:** a planted business change must move its week at least 10% against the untouched data *and* leave the week at least 10% off its own 4-week baseline. Eligible weeks are those under 10% off their baseline; B1's band is not consulted.
- **Before / after:** before, 7/15 on a set where 3 labels were unobservable and the 2 controls were chosen by B1. After, 7/15 on a set where every label is observable and no case was chosen by B1. Same score, now meaningful.
- **What it taught me:** "who chose the exam" has to be asked of every case, including the controls.

### F-004 The segment scan is noisy on the late rate
- **Date:** 2026-11-29 (Week 2, Task 5, clean-data backtest)
- **What broke:** with the scan set as for every metric (±4 spreads, a 2% impact floor), it flags 34% of clean late-rate weeks against the 10% budget. Orders, revenue and delivery days are within budget (6–9%).
- **How it was found:** the scan's own clean-data backtest, before any case was built (DESIGN-WEEK2 10.7).
- **Root cause:** each segment's weekly late rate rests on a few dozen deliveries, so it swings by several points on its own. And the late rate moves in multi-week episodes (F-001) that sit in each segment's history too.
- **Fix:** none this week. Tuning the late rate's thresholds separately would fit them to make the numbers look good. B1+ and the agent both see the same noisy findings; the scoreboard reports it, and late-rate quiet weeks are where it will show.
- **Before / after:** at ±3 spreads 53% of clean late-rate weeks were flagged; at ±4, 34%. After a calendar-aware band (F-001): to be measured.

### F-005 A dropped dashboard filter is too small to matter on Olist
- **Date:** 2026-11-29 (Week 2, Task 8)
- **What broke:** the dropped-filter template (the dashboard stops excluding cancelled and unavailable orders) failed all 21 draws of its self-check. On Olist those orders are about 1.2% of all orders, so including them moves the dashboard about 1%, far under the 10% materiality bar.
- **How it was found:** case generation.
- **Fix:** left out of this week's plan (DESIGN-WEEK2 10.2's rule), so there are 30 cases, not 31. The template stays, tested on the toy. A dropped filter that would matter on Olist (for example a lost date window) would be a different, less realistic bug.
- **Before / after:** 0 of 1 case generated.

### F-006 The model will not support a cause nobody documented
- **Date:** 2026-11-30 (week 2, error analysis of the first full eval)
- **What broke:** in 33 of 90 agent runs no hypothesis survived, so the agent abstained. The code rules barely acted: 2 downgrades, both failed re-runs. The model itself labelled 38 hypotheses "unclear" and 16 "ruled out". In 17 of those 33 runs the scan had flagged a segment. Example: dev-002, where `price_band = 50-100` was 4.4 spreads outside its band. The model wrote "no supporting change-log explanation; whether an undocumented change…" and labelled it unclear.
- **How it was found:** error analysis of the saved runs (evals-skills: look before fixing).
- **Root cause:** the test-loop prompt never says what "supported" means. The model reads it as "the reason is known", not "the evidence shows the claimed move". The spec's right answer for an undocumented business change is supported with cause id "unknown" (DESIGN 5.1).
- **Fix:** none this week (owner's call, 2026-11-30: week 3). Decided (D-041): code labels "supported" from the cited evidence, and the model only proposes, tests and rules out. A prompt-only fix was considered and rejected; the cloud-RCA study found prompts alone do not fix agent reasoning.
- **Before / after:** before (first eval, pre-review code), agent cause type 0.22 [0.10, 0.37], abstained 0.46. After: to be measured in week 3.

### F-007 The agent says "no real change" with confidence on real causes
- **Date:** 2026-11-30 (week 2, error analysis of the first full eval)
- **What broke:** 29 of 90 agent runs answered "no real change" with medium or high confidence on a case with a real cause.
  - 7 were dashboard or definition cases (wrong_date_column 2, freight_excluded 2, counting_rule_changed 3). B1+'s own facts (a mismatch, a new version) contradicted the answer.
  - 22 were changes that stayed inside the noise band: two_dim_drop 9, mix_shift 6, segment_drop 3, timezone_shift 3, two_causes 1.
- **How it was found:** error analysis of the first full eval; the final review had predicted the first group (I5).
- **Root cause:** the classify overrides only blocked "no change" while a segment was flagged. For the band group, the agent inherits B1+'s calendar-blind band (F-001): its evidence says "inside the band", so "no change" looks supported.
- **Fix:** the first group is fixed by D-040 ("no real change" refused against a mismatch, a new definition or a moved total; a supported "no change" needs quiet facts), measured in the second eval. The band group waits for week 3's calendar-aware band.
- **Before / after:** before, 29 of 90 runs. After the D-040 fix: see the second eval.

### F-008 The test loop runs out of steps before it labels
- **Date:** 2026-11-30 (week 2, error analysis of the first full eval)
- **What broke:** 20 of 90 agent runs hit the 12-step limit. Their hypotheses that were never labelled stayed "unclear".
- **How it was found:** `stop_reason` in the saved runs.
- **Root cause:** the model spends steps on more tools (average 9.8 steps) and labels last. The prompt shows the steps left but not how many hypotheses still need a label.
- **Fix:** none this week (week 3). Proposed: show the unlabelled count beside the steps left, and allow labelling several hypotheses in one step.
- **Before / after:** before, 20 of 90 runs. After: to be measured in week 3.

- **F-001 after (week 3, D-044):** the total's band now leaves calendar-event weeks and the week after out of its history. Clean-week false alarms, total band alone: revenue 2017 0% -> 3.1%, delivery days 2018 0% -> 6.2%; the other metrics are unchanged. Delivery days now registers the strike weeks (2018-05-28, 2018-06-04: "moved"). Segment bands keep their whole history (the owner's call; on them the calendar pushed B1+'s false alarms to 25%). Finding: a median band barely narrows when a minority of weeks is dropped, so this is a modest fix. The case-level effect is measured at the checkpoint.

### F-009 A big segment "explained" a broad drop just by being big
- **Date:** 2026-11-30 (week 3, the checkpoint's smoke run, before the eval)
- **What broke:** in the strike week (orders −47%), the agent named credit card (about three-quarters of orders) among six segments. Putting credit card back restored the total into its band, so the calendar rule saw a segment that "explains" and answered "internal business change", routed to payments. The right answer is an external event. Also, the model named six segments, so the put-it-back test (3 at most) never matched its hypothesis.
- **How it was found:** the one real smoke investigation before the checkpoint eval.
- **Root cause:** "the total comes back" is necessary but not sufficient. A segment big enough restores any broad move.
- **Fix:** "explains" also needs the rest of the total to be normal without the claimed segments (D-046 amended). No threshold is involved; it uses the total's own band. Hypotheses are capped at 3 segments. Three tests on the toy shop, including a broad 30% drop where 95% of the shop is put back.
- **Before / after:** the smoke run answered "internal business change, payments"; after the fix, see BUILD_LOG.

### F-010 A missing day counted as three causes
- **Date:** 2026-11-30 (week 3, error analysis of the checkpoint eval)
- **What broke:** on dev-016 (missing day) and dev-019 (partial day), 3 agent runs had three supported data-bug hypotheses, one per table (orders, order_items, order_payments). The adjudicator counted "3 causes survived; exactly one is needed" and abstained.
- **How it was found:** reading the abstaining runs' hypotheses and adjudicator reasons.
- **Root cause:** causes were counted by type and object, and a data bug's object is its table. A missing day fails the checks on every table that day touches.
- **Fix:** data bugs count as one cause whatever their table (D-050, item 3). The classification still names one table, as before.
- **Before / after:** 3 of 90 agent runs abstained this way at the checkpoint; 0 of 90 in the re-run (dev-016 and dev-019 are now 3/3).

### F-011 The model's hypothesis list decided what got tested
- **Date:** 2026-11-30 (week 3, error analysis of the checkpoint eval)
- **What broke:** the agent trailed B1+ by 0.24 on cause type (0.42 vs 0.67), and the whole gap was abstentions on cases B1+ got right. In 22 of the 29 abstaining runs, the model had ruled out the true cause, or had never proposed it, so code never tested it:
  - never proposed: dev-002 (all 3 runs) proposed one data-bug hypothesis, ruled it out, and left the flagged segments untested;
  - ruled out against the evidence: a truncation case's data bug while a check had failed (dev-021), "no real change" on two quiet weeks (dev-027, dev-030), definition and dashboard bugs whose rules pass (dev-024, dev-023, dev-026).
- **How it was found:** error analysis of the checkpoint, reading every abstaining run's hypotheses (labels, pairs) against B1+'s facts.
- **Root cause:** D-041 let code decide "supported" but left two things with the model: which causes exist to be tested, and a rule-out that ended testing. Both are unchecked model choices sitting before the code rules.
- **Fix:** D-050. Code adds a hypothesis for every cause its own stages point to (failed check, mismatch, new definition, each top flagged segment, no change), and a passing test outranks the model's rule-out. Six tests.
- **Before / after:** agent cause type 0.42 [0.28, 0.57] -> 0.72 [0.58, 0.86]; abstained 29 of 90 runs -> 0 of 90. No run that was right before went wrong (paired by case and run; the model's earlier replies were cached, so only code changed). Against B1+: -0.24 [-0.36, -0.14] -> +0.06 [-0.02, +0.16], level within noise. Right answers supported by model hypotheses alone: 40 runs, by code's alone: 15, by both: 3.

- **F-006, F-007, F-008 after (week 3 checkpoint re-run, D-041, D-047, D-050):**
  - F-006: on the 15 business cases the agent's cause type is right on 25 of 45 runs (0 of 45 in week 2). Its segment is right on 12 of 45, the same rate as B1+ (4 of 15).
  - F-007: 23 of 90 runs still answer "no real change" on a real cause (29 in week 2's first eval). Every one is a change inside the bands (two_dim_drop 8, mix_shift 6, segment_drop 5, timezone_shift 3, two_causes 1); the dashboard and definition group is gone. B1+ misses the same cases. This is detection, not reasoning: it is the next largest failure.
  - F-008: 18 of 90 runs still hit the step limit, but it no longer costs a verdict: verify runs the required tests after the loop.

### F-012 The classify step can contradict the adjudicated cause
- **Date:** 2026-11-30 (week 3, the checkpoint re-run)
- **What broke:** on two quiet weeks (dev-027 run 1, dev-030 run 1), the only supported hypothesis was "no real change" and the adjudicator said "one cause survived (h1)", but the classify step's model answered "internal business change", with high confidence. No override caught it: the overrides check data bugs, dashboard and definition claims, and "no change" against flags, but not a business answer against a quiet week.
- **How it was found:** reading the re-run's remaining wrong runs.
- **Root cause:** after D-041 and D-050, code decides every hypothesis, but the cause type is still the model's pick, checked only by B1+'s facts, not by which cause the adjudicator kept.
- **Fix:** tried and undone (D-051). Making the cause type the adjudicated winner's fixed these 2 runs but broke 6 others: on within-band business weeks (dev-001, dev-007, dev-011 x3, dev-014) the model ruled out "no real change" after putting the segments back, code's in-band test supported it anyway (D-050), and the model's classify pick, "business change", was the right answer. Agent cause type 65 -> 60 of 90. Still open; the fix belongs with F-007: code should test the model's in-band business claim instead of choosing between the two readings.
- **Before / after:** 2 of 90 agent runs, unchanged. The undone attempt: 65 -> 60 of 90.

### F-013 The model's prompts changed between runs of the same code
- **Date:** 2026-11-30 (week 3, measuring D-051)
- **What broke:** a re-run that should have reused every cached model reply made 179 fresh calls. dev-014 run 0 took a different path from its third tool call and reached a different answer, with no code change on its path.
- **How it was found:** a run that lost its right answer under D-051 without the model disagreeing; diffing its saved investigation against the previous run's.
- **Root cause:** DuckDB sums floats in parallel, so the last digits of a sum change from run to run (6399.320000000001, then 6399.32). Tool results went into the prompt with every digit, so the prompt changed, the cache missed, and the model answered afresh. The adjudicator was never affected (it compares to a relative 1e-9).
- **What it changes in earlier claims:** the week-3 checkpoint re-run (D-050) said "the model's replies were cached, so only code changed". Most were; some were not, so its paired comparison carries some run-to-run noise on top of the code change. Its direction and size stand: 27 runs gained against 0 lost cannot come from noise that moves a handful of runs.
- **Fix:** D-052, round the floats in tool results to 6 significant digits.
- **Before / after:** see BUILD_LOG (two passes of the same code; the second should make no fresh call).

### F-014 A SQL result's row order changed between runs of the same code
- **Date:** 2026-11-30 (week 3, measuring D-053)
- **What broke:** luna's dev-004 run 1 stopped at the step limit in the three-run luna eval, then finished in 11 steps in the escalation eval, with no code change on its path. So the escalation fired on 18 runs, not the 19 the replay predicted, and the eval made $0.03 of fresh calls where it should have made none.
- **How it was found:** checking the escalating row against the replay's prediction run by run; diffing the two saved investigations. Every tool call and result matched up to the ninth call, a `run_sql` the model wrote with no ORDER BY: the same 15 rows came back in a different order.
- **Root cause:** DuckDB returns rows in no fixed order unless the query asks for one, and parallel execution makes that order change from run to run. The rows went into the prompt as they came, so the prompt changed and the cache missed (the same family as F-013).
- **Fix:** three causes, found one at a time by running the same eval twice and diffing every saved run. (1) A query with no ORDER BY: the guard adds ORDER BY ALL (D-054). (2) Ties under the model's own ORDER BY (`ORDER BY rows DESC`, dev-004 and dev-017): the guard appends the output column numbers as tie-breakers (D-054, amended). (3) A value on the 6-digit rounding edge: the true 2143.925 came back as 2143.9249999999997 and rounded the other way (dev-001): every float is rounded to 12 digits first, in tool results and in the B1+ summary (D-052, amended). Not covered: a `SELECT *` with its own ORDER BY that leaves ties.
- **Before / after:** 1 of 90 luna runs took a different path between two evals of the same code. A second pass of the escalation eval, same code again, moved a different run the other way (dev-001 run 0 now finished without escalating, dev-004 run 1 escalated) and spent $0.18 on fresh calls; the scores happened to come out identical. After all three fixes, two passes of the escalation eval (b1plus, agent, escalating; 30 dev cases, 3 runs): the second spent $0.00, every score matched, and no saved run differed from its twin in any tool call or result (270 model runs).

- **F-007 after (week 3, D-057, the share-shift test):** B1+ now names the business change on dev-005, dev-009, dev-010 and dev-011 (cause type 20 -> 24 of 30), with no false alarm on the four quiet weeks. The agent gains the same cases (dev-005 3 runs, dev-009 3, dev-010 2) but loses 3 runs on in-band cases it used to win by luck (dev-001 2, dev-008, dev-014): there the model's classify pick said "business" while code's in-band test supported "no change" (F-012), and with fresh replies the pick went the other way. Agent "no real change" on a real cause: 23 -> 18 of 90 runs. Still missed by both rows: dev-001, dev-006, dev-007, dev-008, dev-014 (drops inside every band and below every share threshold) and dev-020 (timezone). Next: test the model's in-band claim in code (the claim test), which F-012 also needs.

### F-015 The search_docs tool spends the agent's steps
- **Date:** 2026-11-30 (week 3, the share-test eval)
- **What broke:** step-limit stops went from 21 to 41 of 90 agent runs. The model called search_docs 234 times (2.6 a run, up to 6), mean steps 9.2 -> 10.8. 5 of the agent's 10 lost runs newly stopped at the limit (dev-001 run 2, dev-008 run 1, dev-014 run 1, dev-022 run 2, dev-024 run 0).
- **How it was found:** comparing the share-test eval with the F-014 check, run by run: stop reasons and tool calls of every run whose cause type changed.
- **Root cause:** a search is one of the 12 loop steps, like a SQL query, and the model searches early (often its first call) on cases where no document changes the answer. None of the dev cases needs a document yet: the retrieval cases come in Task 12.
- **Fix:** not yet. Options: code runs one search from the alert before the loop and shows the top hits, so the model rarely needs to search; or searches take no step but are capped.
- **Before / after:** 21 -> 41 of 90 runs at the step limit with search_docs; after D-058 (a served search uses no step, 2 a run), 26 of 90 (`evals/results/week3_step_budget.md`). Searches served 234 -> 150. The agent's cause type 66 -> 71 of 90 (7 runs gained: dev-008, dev-010, dev-014, dev-022 x2, dev-024, dev-030; 2 lost: dev-027 runs 0 and 1, a quiet week answered as a business change). Against B1+: -0.07 [-0.12, -0.02] -> -0.01 [-0.09, +0.04], level. Owner 0.68 -> 0.73, why 0.62 -> 0.68.

### F-016 A model-written dimension name reached raw SQL
- **Date:** 2026-12-01 (week 3, the final whole-branch review, finding C1)
- **What broke:** a hypothesis's pairs went into `restore()` from the classify and cascade paths with no check, and `restore()` writes the dimension into SQL. Only the put_it_back tool checked it. The reviewer showed a dimension such as `CAST((SELECT content FROM read_text('<file>')) AS INTEGER)` runs on the read-only connection and puts a local file's text into the error message. It needs an event week and a mixed hypothesis, so it was unlikely, but it broke two hard rules (every model-written query through the guard; read-only and nothing leaks).
- **How it was found:** the fresh reviewer, with a probe test.
- **Fix:** `restore()` refuses a pair outside the metric's dimensions before any SQL is written (its evidence then has no query), and `hypothesize` drops such pairs when the hypotheses are made. Two tests.
- **Before / after:** before, the probe read a file; after, `cannot_run: unknown dimension`.

### F-017 The claim test's bar did not match what was tested
- **Date:** 2026-12-01 (week 3, the final review, findings I1 and I2)
- **What broke:** (1) the agent's route accepted any hypothesis citing a business entry, including ruled-out and non-business ones, for up to 15 segments per entry; the bar was calibrated for one. (2) B1+'s rule links a state name to both state dimensions, but the backtest scored only the segment the generator wrote about, so B1+ tested two segments at a bar set for one.
- **Fix:** the agent's route takes only live business-change hypotheses and at most 2 segments per entry (the most a case entry names); the backtest counts the generator's segment and every segment B1+'s rule links. New bars: orders 3.5, revenue 4.0, delivery days 3.0 (was 2.5); late rate 4.5, above its share bar, so by D-064's stop rule the claim test is off for late rate. Findings are re-sorted after the agent's claim flags (M1).
- **Before / after:** measured in the week-3 final eval; no eval ran on the old bars.

### F-018 Parallel runs raced on one cached reply
- **Date:** 2026-12-01 (week 3, the final review, finding I3)
- **What broke:** the agent and B2 rows share their first prompt. With workers, both missed the cache at once: two paid calls, different hypotheses for the two rows (noise in "agent vs B2"), the last write winning the cache (a later replay could get the other row's reply), and a third thread could read a half-written file.
- **Fix:** one lock per cached prompt around check, call and write, and an atomic write (`os.replace`). A test: three threads, one prompt, one paid call. Also (I4) a run finished before the money ran out is kept, every run cut short is named, and (I5) a test now refuses calls the way the real client does.
- **Before / after:** the cancelled final eval had made no model call when it was stopped.

### F-019 The timing rule threw away correctly read traces
- **Date:** 2026-12-01 (week 3, the final eval)
- **What broke:** the agent lost to B1+ on cause type, -0.07 [-0.12, -0.02] (0.75 vs 0.82), and on the traced business cases, 0.54 vs 0.67, so D-064's pass rule failed. The agent abstained in 28 of 345 runs.
- **How it was found:** error analysis of the saved runs of every case the agent lost (dev-005, 009, 076, 079, 086, 097, 100, 110, real-003): the right hypothesis was there, sourced to the right entry and claim-flagged (dev-100 read "Curitiba and its state" as PR), but left unclear with "the claimed start ... is more than 2 days from the first low day". 40 runs had a hypothesis fail on timing; in 38 the claimed start was the cited entry's date; 19 of the 28 abstentions came from it.
- **Root cause:** the timing rule (D-041) reads the claimed start as the day the change began. A change-log entry is written when the change is decided or announced, up to 6 days before it shows in the data; the model, correctly, gave the entry's date.
- **Fix:** D-070. With a cited business entry, the change may show after the claimed start, up to the end of the alert week; a low day more than 2 days before it still fails. Two tests.
- **Before / after:** same code otherwise, 115 dev cases, 3 runs; the loop's model replies all came from the cache ($0.06). Agent cause type 0.75 -> 0.81; against B1+ -0.07 [-0.12, -0.02] -> -0.01 [-0.05, +0.03] (level); owner -0.02 -> +0.06 [+0.01, +0.13] (ahead); traced family 0.54 -> 0.70 (B1+ 0.67); abstentions 0.08 -> 0.02. Ten cases gained, none lost (dev-005, 009, 079, 082, 086, 096, 097, 099, 100, 110). Reports: `evals/results/week3_final_eval_before_d070.md`, `evals/results/week3_final_eval.md`.

### F-020 Business changes hidden inside a band too wide to see them
- **Date:** 2026-12-01 (week 4 push, from the week-3 final eval's error analysis)
- **What broke:** 14 dev business changes were answered "no real change" by both B1+ and the agent, every one at the "something happened" gate: the total sat inside its normal band and no segment was flagged. The 2017 bands are very wide because their history holds Olist's launch ramp-up (dev-014: revenue fell 38% with the band's low edge at -38.1%). In 8 traced cases the model had named the right entry and the right segment, and putting that segment back restored the total, but the segment scored 2.2 to 3.9 spreads, under the claim bar (revenue 4.0, orders 3.5).
- **How it was found:** error analysis of the saved runs of every business case both rows missed.
- **Root cause:** one bar for every flag. A segment the model reads from a written entry is held to the same bar as any segment of any week, which was set for B1+'s keyword rule testing every entry it links.
- **Fix:** D-071, the lead test. The agent's one written lead gets `lead_k` 2.0 (from a per-segment-week backtest on clean data), if putting the segment back closes at least half of the move and the timing rule passes. One fix after the first eval: the lead's statistic leaves out the share move (dev-106, a red herring that passed on its share alone); chosen after seeing that case.
- **Before / after:** 115 dev cases, 3 runs, replies cached ($0.00). Agent cause type 0.81 -> 0.88; against B1+ -0.01 [-0.05, +0.03] -> +0.06 [+0.01, +0.12]; owner +0.06 -> +0.13 [+0.06, +0.21]; traced family 0.70 -> 0.96 (B1+ 0.67). Eight cases gained (dev-073, 074, 076, 077, 087, 088, 098, 101), none lost. Quiet and red-herring wrong runs 4.0 -> 4.0 cases. First run before the one fix: cause type 0.87, wrong runs 4.33 (dev-106 1/3). The 6 untraced business misses (no entry to read) are still missed: that needs a growth-aware band (approach B, not built).
- **What it taught me:** the extra row was worth building. `b1plus_lead` (B1+ with the same bar) also reaches 0.88 with no new false alarm, so on dev the gain comes from the lower bar and the "closes half" check more than from the model's reading. The multiple-testing argument for keeping the bar from B1+ did not show on 18 quiet and red-herring cases. Reports: `evals/results/week4_push_a_first.md`, `evals/results/week4_push_a.md`.

### F-021 Quiet late-rate weeks flagged by a segment that does not move the total
- **Date:** 2026-12-01 (week 4 push)
- **What broke:** on three quiet late-rate weeks (dev-069, dev-072, dev-108) both B1+ and the agent answered "business change". A small segment's late rate left its own band while the total moved 0.0003 to 0.0006 points, inside its band; putting the segment back moves the total *further* from its baseline (dev-069: MG +0.40 points, cool_stuff +0.29, against +0.06 observed).
- **How it was found:** the week-3 final eval's error analysis.
- **Fix tried:** D-072. With the total inside its band, a flag counts only if putting the segment back closes half of the move.
- **Before / after (`evals/results/week4_push_a.md` -> `evals/results/week4_push_c_tried.md`, $0.66):**
  - B1+'s quiet and red-herring misses went 3 -> 0.
  - The agent's went 4.0 -> 2.67 cases; it needed to fall by 2.
  - Five business cases got worse in both rows (dev-004, 011, 039, 041, 042), and "business, no trace" fell 0.80 -> 0.63. The agent was no longer significantly ahead of B1+ (+0.05 [-0.00, +0.11]).
  - The pass rule failed, and no single fix could pass it, so C was reverted. The three quiet weeks stay open.
- **What it taught me:**
  1. "Does putting it back close half the gap?" is the right question for a segment's own band flag, and the wrong one for a share flag. A mix shift is spread across segments by definition. It is also wrong when the put-back overshoots because the rest of the business grew.
  2. **A second defect:** with no flag counting, code supported "no real change" on dev-069 and dev-072 in every run, yet the model's final answer abstained (dev-072, 3 of 3) or named a business change (dev-069, 1 of 3). The agent's answer does not always follow code's supported verdict. That is for after the freeze, measured on held-out, not tuned on dev now.

### F-022 The held-out set could not avoid dev weeks
- **Date:** 2026-12-01 (week 4, the freeze)
- **What broke:** `generate --split heldout` stopped at case 3 of 40: `segment_drop` found no draw that passed in 41 tries. Nothing was written, so the seal held.
- **How it was found:** the first held-out generation run. Counting with the dev cases only: of each metric's eligible weeks (history, no real event, quiet on the untouched data, every check passing), dev already uses 21 of 25 on orders, 22 of 25 on revenue and 10 of 10 on late rate. Only delivery days (0 of 34) was free. D-073's rule "never on a dev case's (metric, week)" left 3 or 4 weeks a metric.
- **Fix:** D-073 amended, as its own revisit line said. Dev weeks are allowed, and the guard is narrowed to exact copies: a held-out draw may not repeat a dev case's template, metric, week and planted change (`case_key`). The first narrowing, (template, metric, week), still failed at the first `mix_shift`: dev's 8 mix shifts sit on the only 5 late-rate weeks where one passes its self-check. Test-first both times: the copy test failed before each change; one test pins that another template's week is allowed, one that a different planted change on the same week is not a copy.
- **A third stop, not the guard:** with copies only avoided, generation reached case 32, a `mix_shift_traced`, and found no passing draw in 41 tries. That template rarely passes its self-check: dev's 8 needed 1 to 23 redraws (about 12 on average), so 41 straight failures happen about 4% of the time. Its fraction has two decimals, so exact copies are rare. The redraw budget, `MAX_REDRAWS`, went from 40 to 100. Draws are fixed by seed, so every dev case that passed within 40 tries is unchanged; only a draw that would have given up keeps going.
- **Before / after:** generation failed at case 3 (dev weeks avoided), then at case 6 (template and week avoided), then at case 32 (redraw budget) -> see the BUILD_LOG entry for the final run.
- **What it taught me:** Olist has only about 25 quiet, well-checked weeks per metric, and 112 dev cases already sit on almost all of them. Held-out cases are new planted changes on the same weeks the thresholds were tuned on, so they test tuning to the dev *cases*, not to the dev *weeks*. That limit goes into the held-out report. The second dataset is the test of new ground.

### F-023 The held-out target was missed: the agent ties B1+
- **Date:** 2026-12-02 (week 4, the one held-out run)
- **What broke:** D-059's target, fixed in advance: on sealed held-out cases the agent beats B1+ by at least +0.15 on cause type, with where and owner ahead. On the 40 held-out cases the agent scores 0.86 on cause type against B1+'s 0.85: +0.01 [-0.05, +0.07]. Where is -0.04 [-0.15, +0.07] and owner +0.07 [-0.02, +0.18]. No difference against B1+ is claimable, and +0.15 is outside the interval.
- **How it was found:** the held-out run, once, on the agent frozen at `freeze-week4` (`evals/results/heldout_olist.md`, $0.90).
- **Fix:** none. D-059 says the result is published as it is and the target is not lowered. Any agent change from here is "v2", reported in its own table, because held-out is no longer blind.
- **Before / after (dev -> held-out), agent minus B1+:** cause type +0.06 [+0.01, +0.12] -> +0.01 [-0.05, +0.07]; where +0.05 -> -0.04; owner +0.13 [+0.06, +0.21] -> +0.07 [-0.02, +0.18]. The agent's own cause-type score barely moved (0.88 -> 0.86); B1+ rose (0.82 -> 0.85), mostly on traced changes (0.67 -> 0.90).
- **What it taught me:**
  1. The dev lead was partly tuning and partly the draw. The lead test (D-071) won 8 dev cases and rescued no held-out case: B1+ already caught 9 of the 10 traced held-out changes.
  2. The agent and B1+ miss the same five held-out cases, because the agent's verdict rests on the same scan. An agent built on a detector cannot beat that detector by much on "did something happen, and what kind".
  3. Where the agent is clearly ahead is against a single prompt (B0: +0.33 cause type, +0.44 owner; B0 calls 0.88 of data bugs a business change) and a ranker (+0.63). What it adds over the rules is the written, re-runnable report, which this scoreboard does not score.
  4. One thing got worse with the model in the loop: naming the segment on untraced business changes (0.37 against B1+'s 0.60).

### F-024 On a second dataset the statistics weaken, and the model does not make up for it
- **Date:** 2026-12-02 (week 4, the transfer set, D-076)
- **What broke:** on 15 sealed cases on UCI Online Retail, cause-type accuracy fell for every row that stands on Sherlog's statistics, by about the same amount: the agent from 0.86 (Olist held-out) to 0.67, B1+ from 0.85 to 0.60, `b1plus_lead` and the cascade from 0.88 to 0.67. The agent, the cascade and `b1plus_lead` gave the same answer on every case.
- **How it was found:** the one transfer run (`evals/results/transfer_online_retail.md`, $0.40), on the frozen agent with configuration only. The calibration had predicted the first failure below before any case existed.
- **The failures, by cause:**
  1. **Quiet weeks flagged** (2 of 2): the segment band, 4 spreads wide, was set on Olist. On this data's 28 clean weeks the segment scan flags 20% to 31% of weeks. On Olist the same scan flagged 3% to 42% of clean weeks (median 12.5%; `evals/results/backtest_olist.md`), so this is not clearly worse than Olist; it is high on both.
  2. **A business change read as a data bug** (1 of 12 real causes): one segment, registered customers, is about 93% of the business. A large drop there emptied one day below the completeness threshold (377 rows against about 1,894 expected), the trace of a lost load.
  3. **Real changes inside the band** (2 of 12): weekly swings of 20% to 40% are normal here, so 11% and 26% drops were "no real change".
  4. **The injection case went untested,** because its underlying change was never detected (as dev-109 on Olist).
- **Fix:** none here. Each is a v2 candidate with a pass rule to write first: a per-dataset segment band width calibrated like the other thresholds; a completeness check that asks whether the empty day is spread across segments (a lost load) or concentrated in one (a business change); a band that knows the data's own noise level. None was tuned on these cases, and these cases are no longer blind.
- **Found by the final review:** the transfer set's avoid list held only dev cases, and this dataset has none, so it did not avoid the shake-out's cases, whose metric, week and parameters the generate command had printed. Counted afterwards, printing only the counts: 0 of 15 transfer cases copy a shake-out case; 3 share a metric and week with one. No shake-out answer or score was read and nothing was tuned, so the run stands. Fixed test-first: a sealed split now avoids every open case of its dataset (dev and shake-out).
- **Before / after:** Olist held-out -> transfer, cause type: agent 0.86 -> 0.67; B1+ 0.85 -> 0.60; triage 0.96 -> 0.93 (agent). No agent code changed.
- **What it taught me:**
  1. The configuration-only design held: a new dataset ran end to end, through every row, with no agent code change and no crash.
  2. What may not carry over is the calibration baked into agent constants (the segment band width, the completeness ratio); the dimension choices made for this dataset (basket bands, a customer type that is 93% one segment) are an equally plausible cause, and 15 cases cannot tell them apart. The per-metric thresholds carried over because they are re-measured per dataset; the constants were set once, on Olist.
  3. The model again added nothing over the rules on cause type. It matched `b1plus_lead` case for case.

### F-025 A dashboard that shows too little is reported as "+52.4%"

- **What broke:** on the daily dashboard case (a filter that drops the north, so the dashboard shows 10 sales where there were 21), the report says "a +52.4% gap" and the model proposed double counting, a filter that stopped applying, and a wrong date field: three ways to show too much. The answer (dashboard bug, its owner) was right; the named cause, `wrong_date_column`, was not, and it was given with high confidence.
- **How it was found:** reading the ten daily reports after the real-model check (D-080, task 9).
- **Why:** `agent.reconcile.gap` is an absolute value, so the direction never reaches the model, and the report's number format prints `gap_alert` with a plus sign, as if it had one.
- **Fix:** none yet. The same code and words serve weekly data, whose prompts and reports must not change in this branch. A fix would give the gap a direction in the summary and the report, and re-record the smoke sets.
- **Before / after:** daily smoke set: cause type 10 of 10, false causes 1 of 10 (this one). Not tuned for.
- **What it taught me:** an absolute number printed with a sign states something nobody computed.

### F-026 The segment scan flags one-airline bad days on a third of quiet days

- **What broke:** calibrating the airline replay (D-082) on January to November 2022, no band and scan setting kept quiet days within the 10% budget. The scan flagged a segment on 21.2 to 35.6% of quiet cancellation days at every scan band on the grid (late arrivals 2.7% and up, flights 9.0% and up).
- **How it was found:** the band backtest (`python -m evals.cli backtest --dataset airline --bands`), before any December day was looked at. Counting the flags by segment showed big airlines on their own bad days (Delta 31 days, United 23, YX 21, American 15), not small noisy ones, and no infinite distances.
- **Why:** a flagged move had to be at least 2% of the total's level (D-031). A cancellation rate near 1.5% makes that 0.03 points, so any airline's bad day passed, even one the total's band did not see.
- **Fix:** D-083, test-first. An optional dataset setting, `scan_min_push`: a segment is flagged only if its own move shifts the total by that many of the total's normal spreads. The band backtest chooses it with the band and scan band. Unset for Olist and Online Retail, whose scores are unchanged (`same_scores`).
- **Before / after (quiet days flagged, January to November 2022):** no setting fitted before. After: band_k 4, scan_band_k 6, scan_min_push 1: flights 9.9%, cancellations 7.2%, late arrivals 1.4%. With band 3.5 and scan band 4, every alert day that had a flagged segment kept one (17, 13 and 2 days).
- **What it taught me:** a floor measured against a number's level means something different for every number; measured against how much the number normally moves, it means the same thing everywhere.

### F-027 The model ruled out Southwest because the news explained it

- **What broke:** in the paid airline replay (`r002`, D-082), on 27 December 2022 the agent abstained on the cancellation rate (17.2% against a usual 1.2%). Putting Southwest back returns the national rate to normal, and the free statistics named Southwest and its desk on 27, 28 and 29 December.
- **How it was found:** scoring the saved run against the expected answers written before it (`scripts/replay_report.py`); the record shows the model's rule-out note.
- **Why:** the model read the dated note on Southwest's reduced schedule, wrote that the rise "is explained by the documented storm-driven operational disruption and reduced schedule, not an unexplained internal business change", and ruled out the only hypothesis naming Southwest. No cause survived, so the adjudicator abstained ("0 causes survived; exactly one is needed"). A documented cause was treated as a reason to drop the hypothesis instead of a reason to keep it.
- **Fix:** none in this branch; it would change Olist's prompts and scores. Proposed: a model rule-out of a hypothesis whose segments, put back, return the total to normal is refused by code unless a cited check failed, the same way code already overrides labels (D-047).
- **Before / after:** paid run, every alert day: model 13 right, 8 wrong; statistics alone (`r001`) 15 right, 6 wrong. Not tuned for.
- **What it taught me:** "explained" and "ruled out" are opposites, and the model can confuse them when a note supplies the explanation.
- **Update (2026-12-03, D-086): the diagnosis.** The rule-out stood because a test failed, not because code obeyed it: `decide()` already keeps a hypothesis whose test passes. h2 claimed WN began on 27 December, the alert day; put-it-back said `explains`; but WN's first high day was 21 December, six days off, so the timing check (`_timing_ok`, at most 2 days) refused it. On the daily grain an alert is often one day of a longer incident, and a start no note announces is only the model's guess. The fix (D-086) takes that start from the data on the daily grain; weekly and announced timing are unchanged.
- **Outcome (2026-12-03): kept, by the rule written before the re-run.** Weekly dev cases, replayed from saved replies: every score the same as before the fix. Daily smoke test: unchanged. Airline replay re-run with the fix (`r003`, the day it was found, not a blind test, $0.003): 13 right, 8 wrong, the same tally as `r002`; no day went right to wrong or wrong to right. On 27 December the agent no longer abstains: it names Southwest as an internal business change, but routes it to `operations-desk` instead of `wn-desk`, so it is still scored wrong (F-028). On 4 January an abstention became a named cause on a day not scored.

### F-028 The agent routes a one-airline cause to the airline team's general desk, not that airline's desk

- **What broke:** in the airline re-run with F-027's fix (`r003`), on 27 December 2022 the agent now names Southwest (WN) as the cause, but sends it to `operations-desk`, the owner of the whole airline dimension, instead of `wn-desk`. Still scored wrong.
- **How it was found:** comparing `r003` with `r002` day by day while checking F-027's fix.
- **Why:** the rules route a segment through `_lookup_segment` (`agent/route.py`), which reads the per-segment owners added for the airline data (D-082). The agent's own routing (`route_agent` in `agent/agent_classify.py`) still looks up the dimension's owner only, so it never sees `segments` in `context/airline/owners.yaml`.
- **Fix:** none yet. The v2 test allows one agent change (F-027's), and Olist lists no per-segment owners, so this cannot change any v2 result. Proposed after v2: `route_agent` uses `_lookup_segment`, with a test.
- **Before / after:** not fixed; the airline replay stays at 13 right with the model on.
- **What it taught me:** two code paths answering the same question (who owns this segment?) drift apart; one lookup should serve both.
- **Update (2026-12-03, D-087):** the lookup was part of D-087's change and was reverted with it (F-029). Still open.

### F-029 A report can name one team's segment and send the case to another

- **What broke:** in the v2 run (D-086), 14 of the agent's 120 runs named a top segment whose team was not the team the case was routed to. In all 14, the routed team was the right one.
- **How it was found:** after the run, reading why the agent's owner score (0.65) was far above its where-top-1 score (0.49) on the *which segment* cases.
- **Why:** two steps choose a hypothesis by different rules. The report's top segment comes from `draft._pairs`: among the supported hypotheses that put-it-back says fully explain, the one covering the least of the total (D-047). The owner comes from `route_agent`: the first supported business hypothesis in the model's own order. When two segments both explain (the *which segment* family by design), the model tends to list the note's segment first, so routing follows the note while the report's top segment follows size.
- **Fix:** none in this branch: the agent is frozen for v2 (`v2-freeze`). Proposed: one choice serves both, the report's top segment and its owner, and the model's reading of a note may break a tie between segments that both explain.
- **Before / after:** owner as written in D-086, agent 0.65 and +0.20 [+0.08, +0.34] over B1+; owner counted by the report's top segment, 0.53 and +0.08 [-0.04, +0.23]. Where B1+ noticed the change, +0.24 as scored and +0.03 [-0.17, +0.22] by the top segment: the final review found that the "reading, not noticing" claim rested on this flaw (`evals/results/v2_olist_extra.md`, `scripts/v2_extra.py`).
- **What it taught me:** a score should not be able to disagree with the report a person reads. The owner score was checked against the label, never against the report's own top line.
- **Update (2026-12-03, D-087): fix tried, failed its rule, reverted.** One choice for the top segment and the owner, with a cited note breaking ties between full explanations. On the dev cases (`evals/results/d087_dev_tried.md`): 12 runs wrong to right, 5 right to wrong; but one family lost 3 runs, and the rule allows one. All 5 losses were runs whose report named a wrong segment while the owner, taken from another hypothesis, happened to be right: F-029 itself. Counted by the top segment, none were lost and 22 gained; that count was picked after the result and decided nothing. Still open; to be judged on the next sealed set, under a rule that counts owner by the top segment.
- **What the attempt taught me:** a keep-or-drop rule must be written in the count the fix is meant to correct. Scored by the old count, the fix's own correction shows up as a loss.

### F-030 The free-SQL baseline's first build slice: drifting prompts, and no word on what an object is

- **What broke:** two faults in the free-SQL row (D-088), both in what the model was shown. (1) Query results went into the next prompt as raw floats. DuckDB's parallel sums differ in the last digits from run to run, so the same run gave a different prompt the next time and missed the cache: replaying the slice changed 3 of 20 runs and cost $0.02 that should have been $0. (2) The prompt never said what an answer's object is, and the row had no way to see a dashboard. Three data-bug answers named "pipeline:load_order_items" or "orders"-like objects that the owners file does not list, so routing fell back to the metric's owner; a dashboard bug could not be answered at all.
- **How it was found:** reading every record of the first build slice (`evals/results/free_sql_slice.md`, 20 dev cases), and replaying it from the cache. The drift was then shown directly: one slice query run 12 times in parallel gave 4 different results (103701.80000000002 against 103701.79999999996).
- **Fix:** results are shown to 6 significant digits, the rounding Sherlog's own prompts use (D-052). The prompt now says what an object is in Sherlog's words, lists the tables, and shows the metric's dashboard query text. That one input is not what Sherlog's model gets (its tools return the dashboard's numbers and a reconcile verdict, not the query); it is the plain agent's way to see the dashboard at all. v2 has no dashboard cases, so it cannot have moved the v2 result. Both test-first. Reasoning misses were left alone: they belong to the baseline.
- **Before / after (the same 20 dev cases, one run each):** where top 1 0.45 -> 0.65, owner 0.55 -> 0.65, cause type 0.70 -> 0.70, false causes 0.05 -> 0.15, validity 0.86 -> 0.83, $0.12 -> $0.08 (`free_sql_slice2.md`). The second slice replayed from the cache with every score the same and $0.00 spent.
- **What it taught me:** a baseline gets the same care as the system it is compared with. The first slice was handicapped by two things Sherlog had long fixed for itself; publishing it would have been a strawman.

### F-031 Two chat lines in the v3 notes would have been read as review scores

- **What broke:** the v3 notes reuse Olist's v2 chat phrases. Two of them hold a bare digit: "paused the ads 4 {who}" and "coffee machine on 3 is fixed btw". Once `review_score` is scanned, its segments are "1" to "5", and B1+'s keyword rule (D-062) matches a code with no letters as a whole word, so these notes would have named review score 4 or 3 to the rules: a false lead planted by the test itself, on every case whose note drew those lines.
- **How it was found:** the new phrase test for `olist_wide` (`tests/test_v2_phrases.py`), which runs the keyword rule over every phrase and 300 whole notes with the cause columns scanned too. It failed on a whole note holding "coffee machine on 3", before any case was generated.
- **Fix:** `evals/datasets/olist_wide_v2_phrases.yaml` rewrites the two lines ("for", "on the third floor"), and none of the new forms holds a digit. Olist's own file is unchanged, so v2 stands as run.
- **Before / after:** 1 failing test, then 223 passing; no case had been drawn, so no number moved.
- **What it taught me:** a phrase that is safe for one set of columns is not safe for another; the leak check has to run against every column a row may scan, not only the hand list.

### F-032 The model's pick misses the column the change is in

- **What broke:** on the sealed v3 set (D-091), the model's pick of columns held the column the change was planted in on 37 of 96 runs. Where top 1: 0.38 for the pick against 0.68 for scanning the whole shortlist; on the hand-column cases it also did worse than the hand list (-0.29 [-0.54, -0.08]).
- **How it was found:** the report's counts from the run records (`scripts/v3_report.py`); the open shake-out had shown the same pattern (12 of 30).
- **Why:** the pick is made before any number is seen, from the alert, the metric and the change log. Without a note naming a column, the model chooses the familiar dimensions; on the shake-out it took a new column only when a note pointed at it. On the hand-column cases its extra picks can also add columns whose correlated segments outrank the planted one. The sealed cases were not opened to confirm case by case.
- **Fix:** none: the result is published as D-091's reading. Column choice stays with code (profile, shortlist, scan everything).
- **Before / after:** not fixed. The prompt was not changed after the open shake-out, so the sealed run tested the frozen design.
- **What it taught me:** choosing where to look, before looking, is cheap for code to do exhaustively and hard for a model to do well; the model's edge is reading text, not guessing which column moved.

### F-033 The v4 report summed cached costs as spend

- **What broke:** the first v4 report ended "Spent on the v4 runs: $2.5118". The runs spent $1.22 (arm A) and $0.01 (arm B).
- **How it was found:** the number did not match the eval logs' "Total spent" lines, read just before publishing.
- **Why:** a score's `usd` counts a reply served from the cache at what it cost when first made (so the cost per investigation stays comparable). Arm B was almost all replayed, so its runs were counted again at full price.
- **Fix:** the report states no spend; the docs quote the eval logs. Test-first: `test_the_report_states_no_spend_from_scores` (RED, then GREEN).
- **Before / after:** $2.51 stated → no spend line. No reading changed.
- **What it taught me:** a figure that looks like money must come from the place that spends it.

### F-034 The deny rules for sealed cases were not in force

- **What broke:** when the v4 deny rule was added, `.claude/settings.json` no longer parsed: the v2 and v3 lines had no trailing comma. A settings file that does not parse is skipped whole, so the rules for held-out, transfer, v2, v3 and v4 cases were all off. The missing comma came in with the v3 line, in an uncommitted edit, so the v3 rule may never have been in force during D-091.
- **How it was found:** checking the file parses before sealing v4 (`json.load` failed at line 7).
- **Why:** a hand edit to a JSON list, with nothing that checks the file.
- **Fix:** the owner approved adding the two commas; the file now parses and lists all five rules. v4 was generated only after that, printing only its count.
- **Before / after:** 0 deny rules in force → 5.
- **What it taught me:** a safety rule you cannot see working is not one. Check the file parses before relying on it. No sealed case was opened while the rules were off (the generators print counts, the reports read scores), but nothing but care stood in the way.

### F-035 An edited report told the new team the old answer

- **What broke:** when a reviewer edited a report (say, from a business change to a data bug, and to a different team), the message written to the new team's simulated outbox still gave Sherlog's old verdict, the old affected object and the old team under "Who should act?". Only the first line said it had been corrected, and it was followed by the old answer's text.
- **How it was found:** an outside review of `main` at `801c79b` (2026-12-04) read `deliver` and the report code side by side. No test or eval caught it: evals approve automatically and never edit.
- **Why:** `deliver` copied the correction into `answer`, but the report prints its verdict from `classification` and its owners from `routing`, which an edit does not change. The one test of an edit checked the corrected owner and that a file existed, never what the file said.
- **Fix:** an edited report is printed from the reviewer's decision: the verdict, the object and "Who should act?" come from the review, and Sherlog's own verdict and routing stay in the message, labelled as the original (`agent/report.py`). The opening line states the corrected verdict before the original text (`agent/graph.py`). Test-first: `test_an_edited_report_tells_the_new_team_the_corrected_answer` (RED, then GREEN). The saved run keeps both: `answer` is what was delivered, `classification` and `routing` are what Sherlog decided.
- **Before / after:** on the toy edit, the delivered verdict line read "internal business change" and the team "regional-sales" → "pipeline / data bug" and "shop-data". No eval number changes: no eval run edits a report.
- **What it taught me:** test what the reader receives, not the fields behind it. A record with two sources for the same fact needs one named as the one that is printed.

### F-036 Main was red for five pushes and the tests did not run there

- **What broke:** the format check failed on one line (`evals/free_sql.py:111`, a comment that made the line too long), so the workflow stopped before `pytest`. Every push to `main` from the free-SQL merge (`44f22f7`) to `801c79b` was red, with the README's badge showing it.
- **How it was found:** the same outside review. The failing format check was known locally and worked around; nobody looked at the workflow runs.
- **Why:** the local routine ran lint and the tests but treated the format failure as a known, harmless item, without checking that the workflow runs the three in order and stops at the first failure.
- **Fix:** the line is formatted. The check to run before a push is now the workflow's own three commands, in its order.
- **What the red hid:** with the format check passing, the tests ran on GitHub for the first time since 3 December and one failed. `test_eval_cases_option_keeps_only_the_named_cases` came in with the same merge; it builds real jobs, so it opens the Olist database, which CI does not have (the raw data is never committed). It now skips without the database, like the other Olist tests. To check for more of the kind, the whole suite was run locally with an empty data folder: 0 failed.
- **Before / after:** 5 red runs on `main` with the tests skipped on each, then 1 red run with 1 test failed of 1,450 → green on `dca9638` (both jobs; 1,414 passed, 36 skipped on GitHub). The local suite with data passed throughout, which is why nobody saw it.
- **What it taught me:** "known issue" is not a state a gate has. If the gate is red, the gate is not running, and whatever it would have caught piles up behind it. A test that passes only on the machine with the data is not checked by "the suite passes here".

### F-037 The site was only ever checked at two screen sizes

- **Date:** 2026-12-04
- **What broke:** on a screen wider than about 2,200 px the home page's big number ran under the text and buttons beside it. A pass over every page then found more of the same kind:
  - the graph's "alert week" label ran past the right edge of the graph at tablet width;
  - on a phone, one story's value label sat on top of the month label, and on every story the alert line ran through the value;
  - on a phone the story tabs were a strip wider than the screen (553 px in 360), so the last stories were cut off or out of sight;
  - tables too wide for the screen said "Scroll sideways" only below 640 px: 5 scoreboard tables were cut off at 768 px and 3 at 1,024 px with nothing said, and 2 tables on phones never had the line;
  - on the airline chart the day line ran through the word "planted".
- **How it was found:** the owner's screenshot of the live site on a very wide screen. Then a script opened all 8 pages in Chrome at 9 widths from 360 to 3,440 px and measured sideways scroll, text off the edge, clipped text and overlapping text, and the captures were looked at one by one.
- **Why:** the number's size followed the screen's width, but its column stops growing once the page reaches its widest (120rem), so past that the number outgrew its column. And every earlier check of the site was at one desktop width and one phone width, so nothing between or beyond them was ever seen.
- **Fix:**
  - the number is capped by its own column's width as well as the screen's (`Hero.tsx`, a container query);
  - graph labels are placed by code: centred when they fit, flush to the edge when not; the value sits beside the alert line, on the side the line has just left; every label has a halo in the page colour (`MetricGraph.tsx`);
  - the story tabs wrap on a narrow screen (`StorySwitcher.tsx`);
  - the "Scroll sideways" line is shown only while its table is wider than its box (`ScrollHint.tsx`, D-095);
  - the planted marker points at its day with the word beside it (`AirlineChart.tsx`).
- **Before / after:** at 2,560 px the number was 1,108 px wide in a 998 px column → 905 px. Tables cut off with nothing said: 2 on phones, 5 at 768 px, 3 at 1,024 px → 0 at 14 widths from 360 to 1,440 px, and the line is never shown where nothing scrolls. Overlapping labels measured: 1 story at 2 phone widths → 0. No eval number changes.
- **What it taught me:** a size that follows the screen inside a box that stops growing will break at some width nobody looked at. Check a layout at the widths it can meet, not the two on the desk, and measure it, since nobody scrolls every page at nine widths by eye.
