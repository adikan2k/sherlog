# DESIGN-WEEK3.md — fix the agent, then retrieval, traps and the CI gate

Week 3 of `docs/GAMEPLAN.md` (section 12), written 2026-11-30 after the week-2 evals.
Read with `docs/DESIGN.md`, `docs/DESIGN-WEEK2.md`, `docs/FAILURES.md` (F-001, F-006 to
F-008) and `docs/DECISIONS.md` (D-040 to D-043). Calls marked **(call)** are mine and
open to correction; everything else was decided with the owner on 2026-11-30.

## 1. Intent

Week 2 built the whole agent and measured it honestly. On 30 planted cases it gets the
cause type right 0.29 of the time, against 0.63 for B1+ (statistics and rules). Its
guardrails held: every cited number re-ran, and it invented no cause. It loses because
it will not commit. On the 15 business changes it got 0 of 45 runs.

Week 3 is the last week before the freeze (week 4 opens by freezing the agent). It has
two jobs, in this order:

1. **Fix the agent**, so it beats B1+ or, failing that, becomes at least as good with
   better reports.
2. **The gameplan's breadth**: a document corpus and retrieval, about 14 new trap and
   real-event cases, the B2 row (the agent without retrieval), and the CI gate.

The owner wants Sherlog's approaches to be better than prior work, not just more
rigorous (memory: innovate beyond prior art). Each fix below says which measured failure
it answers and whether it is new or catch-up.

## 2. Goals, non-goals, anti-goals

**Goals**
- The agent's cause-type score at or above B1+'s on the 30 week-2 cases, measured at a
  mid-week checkpoint with the same paired statistics as week 2.
- Evidence validity stays 1.00 and false causes stay at 0 through every change.
- A corpus, keyword retrieval with a measured embeddings comparison, a retrieval eval,
  the ~14 new cases, B2, and a CI gate running on GitHub pull requests.
- A final eval on all ~44 cases, with the 30 old ones compared paired against week 2
  and the 14 new ones in their own table.
- `FAILURES.md` with before/after numbers for every week-2 failure.

**Non-goals this week:** the held-out set and the second dataset (week 4, after the
freeze); the MCP server (week 4); Docker, the website, the analyst review and the LLM
judge (weeks 4–5); a larger-model comparison (week 5, optional).

**Anti-goals** (would make the week a failure even if every test passes)
- Tuning on the exam: any threshold that equals the case generator's (the 10%
  materiality bar) or that was chosen by looking at which cases it flips.
- Fixes that raise the agent's score by weakening a guardrail: validity, the SQL fence,
  the human approval, or "numbers come from code".
- Giving the agent an advantage B1+ is denied on shared code (section 3.6).
- Breadth crowding out the fixes (the owner chose fixes first).

## 3. Phase 1 — fix the agent (fixes first)

### 3.1 Code decides "supported" (D-041; answers F-006)

The model no longer labels anything supported. Its actions in the test loop become:
call a tool, **rule out** a hypothesis (with cited evidence and a one-line reason), or
finish. After the loop, code **verifies** every hypothesis not ruled out:

1. **Required tests, run by code.** For each hypothesis, code runs the tests its cause
   type needs, unless the model already ran them with the same arguments:
   - business change or external event: `segment_history` for each pair, then the
     "put it back" test (3.2);
   - pipeline data bug: `data_checks` on its object table;
   - dashboard bug: `reconcile`;
   - definition change: `definition_versions`.
   These are ordinary tool calls on the record (`step` = "verify"), so their evidence
   is stored and re-run like any other.
2. **The rule decides.** D-035's rules (as amended by D-040) plus 3.2 and 3.3. Passing
   gives "supported"; failing gives "unclear" with the reason.
3. **The model can still overrule.** A hypothesis the model ruled out, with cited
   evidence, stays ruled out even if its rule would pass (D-041's revisit condition;
   it stops code from supporting an echo the model correctly dismissed).

**Why this is better than prior work:** most root-cause agents let the model judge its
own hypotheses. The cloud-RCA study (PRIOR_ART) found that prompt changes alone do not
fix agent reasoning; this moves the verdict into code. It also removes most of F-008's
cause, since the tests no longer depend on the model having steps left to call them.

### 3.2 The "put it back" test (D-042; answers symptom-for-cause and echoes)

For a business-change hypothesis with pairs P, code computes:

- `observed`: the alert week's total;
- `restored`: the alert week's total with the rows matching **any** pair in P put back
  at their 4-week median level, and every other row as observed. One SQL query gets the
  matching rows' alert-week and baseline-week aggregates (an `OR` of the pairs' filters,
  so overlapping pairs are counted once); code does the arithmetic.
  - count or sum: `restored = observed − matched_alert + matched_baseline`;
  - ratio: numerator and denominator are restored separately, so a mix shift (the
    segment's weight moved) and a within change (its rate moved) are both put back.
- the verdict:
  - **explains** when the restored change against the baseline falls inside the
    total's normal band;
  - **explains part** when it closes at least half of the gap between observed and
    baseline;
  - **does not explain** otherwise.

"Explains" or "explains part" is the business-change rule for "supported". This
replaces D-035's band-or-30% rule for business changes. That rule stays only as a
fallback when the test cannot run (a total with too little history). **(call)**

**Something must have happened first (owner, 2026-11-30).** The put-it-back test judges
*which* segment explains a move. It never decides *whether* there was one, or every
hypothesis would pass on a quiet week. A business change needs one of these first:
- the total outside its (calendar-aware) band; or
- one of its pairs outside its own band (the segment scan); or
- **the calibrated contribution test** (below) flagging one of its pairs.

On a quiet total, "the gap" is the observed total's change from its 4-week baseline, and
"explains part" needs the restored change to be at most half of it.

**The calibrated contribution test.** For each segment, its *contribution* in a week is
how much it moved the total: its change in the metric's own units (rows for a count,
the sum for a sum, its mix and within parts for a ratio), as a share of the total's
baseline. Code computes this contribution for the segment in each past week of its
history, leaving out calendar-event weeks as in 3.5. This week's contribution is flagged
when it is more extreme than the segment's history allows, measured by the same robust
distance as the band (median and MAD).

The threshold `k_contrib` is set by a backtest on clean weeks only (the untouched data,
as in D-031). It is the smallest value at which the test flags at most 10% of clean
weeks for every metric, and it is fixed and recorded in DECISIONS *before* any case is
run. It is never chosen by looking at which cases it flips. If no single value keeps
every metric within budget, the test is off for the metrics that cannot meet it, and the
report says so.

Why this is better than a materiality threshold: it asks whether this segment's
*effect* is unusual for it, with a stated false-alarm rate, instead of whether a number
crossed a line someone picked. Quiet planted changes it cannot separate from noise at a
10% false-alarm rate stay misses, reported as the detector's limit.

It handles three week-2 problems at once:
- **echoes:** putting `region = north` back also fixes the channel totals, but putting
  `channel = web` back alone leaves the total off;
- **two causes:** a hypothesis naming both pairs is restored jointly;
- **quiet changes (F-007's band group):** a segment can sit inside its own band yet
  explain the total's move once put back.

New, as far as two quick searches found (2026-11-30): counterfactual checks exist for
diagnosing agent failures, but not for restoring a segment of a business metric. A
proper novelty search comes before the README claims it.

### 3.3 The timing rule comes back (D-041)

`ProposedHypothesis` gains `starts_on: date | None`, the day the model claims the
change began. When it is set and the pair has a `timing` result, the hypothesis fails
"supported" if `first_low_day` is more than 2 days from `starts_on`. This was the
design's guard against mistaking a symptom for the cause (the cloud-RCA study's 40%
failure), skipped in week 2 (Task 11 ruling).

### 3.4 The step budget (F-008)

- One loop step may rule out several hypotheses at once.
- The prompt shows how many hypotheses are still open beside the steps left.
- Limits stay at 12 steps and 15 tool calls. The verification in 3.1 runs after the loop
  and does not count against them; it has its own cap of 4 tool calls per hypothesis
  and 20 in all. **(call)**

### 3.5 The calendar-aware band (F-001; answers F-007's band group)

- `context/olist/events.yaml`: real, public events with dates and a short note:
  Black Friday 2017, Christmas 2017, the March 2018 delivery crisis, the May 2018
  truckers' strike, the 2018 World Cup, and the dataset's tail (from 2018-08-20). These
  are **real** events, not simulated; each line cites where the date comes from.
- The band leaves out of its history any week that overlaps an event, and the week
  after it. If that leaves fewer than 12 weeks, the band falls back to all weeks and the
  record says so. **(call)**
- This lives in the shared baseline and scan stages, so B1+ gets it too (3.6).
- The clean-data backtest (week 1, D-031) is re-run with the new band, and run for the
  first time for the contribution test (3.2), before any eval.
  If the false-alarm rate rises above the 10% budget, it is logged and the band ships
  only if the owner agrees.

### 3.6 What B1+ gets, and what it doesn't (call, agreed with the owner)

- **Shared stages improve both:** the calendar band (3.5); the new calendar rule for B1+
  (moved, and the alert week overlaps an event, gives `external_event`, the rule D-021
  said "may follow in week 3"); and the event calendar in the summary.
- **Agent-only:** code-decided labels, the put-it-back test on the model's hypotheses,
  the timing rule, retrieval, and the step changes.

So "the agent beats B1+" measures what the model adds, not who got the better band.

### 3.7 Check first, then escalate (D-043, the cascade row)

A new row, `cascade`:
1. One B0-style call nominates up to 3 pairs and a cause type.
2. The cause type is **never** trusted (B0 said "business change" on 84 of 90 runs).
   Code checks the nominated pairs with 3.2, then runs B1+'s rules 1–3 (failed check,
   dashboard mismatch, new definition).
3. If a rule 1–3 fires, its cause type wins. If the pairs pass 3.2, the answer is a
   business change with those pairs. Otherwise the case **escalates** to the full agent.

It is reported with its escalation rate and cost. It is built in phase 1 so the
checkpoint can measure it. If its escalation rate is so high that it costs more than
the agent alone, the report says so (D-043's revisit condition).

### 3.8 The mid-week checkpoint (the owner's rule, fixed in advance)

After 3.1–3.7, run the week-2 eval again on the same 30 cases, 3 runs each, rows b0,
b1plus, agent, ablation, cascade. Compare paired against week 2's second eval.

- **If the agent's mean cause type is at or above B1+'s:** go on to phase 2.
- **If it is below:** run error analysis on the checkpoint and spend **at most one
  more day** on the largest remaining failure. Then re-run the checkpoint.
- **If it is still below after that day:** change the agent's role. B1+ decides the
  cause type, and the agent finds the segments, tests them and writes the report. Then
  go on to phase 2. The role change is logged in FAILURES with before/after numbers.

## 4. Phase 2 — breadth

### 4.1 The corpus (`corpus/olist/`)

About 25–35 short Markdown documents, each with front matter (`id`, `kind`,
`valid_from`, `valid_to`, `simulated: true|false`):
- **Metric definitions:** one per metric version, v1 and v2 where a version exists, so a
  stale definition can be retrieved by mistake;
- **Table notes:** one per table: what a row is, its date columns, known gaps;
- **The event calendar:** one document per event, written from `events.yaml` (real);
- **Incident write-ups:** 8–10 simulated past incidents in the company's voice (a
  duplicate load last spring, a dashboard join that double-counted, a currency switch),
  each marked simulated.

Corpus text is untrusted data like the change log: it reaches the model inside `<data>`.

### 4.2 Retrieval (D-006 as amended; owner: OpenAI embeddings for the comparison)

- **Keyword first:** an SQLite FTS5 index (built into Python's `sqlite3`), built when the
  context is built, filtered by validity dates against the alert week.
- **A new tool, `search_docs(query)`:** returns the top 5 passages with document ids,
  valid dates and a stale flag, stored as evidence like any tool result.
- **Embeddings, as a measured comparison:** OpenAI's small embedding model through the
  existing SDK, cached on disk. Fused with keyword by reciprocal-rank fusion. It ships
  only if fused recall@5 beats keyword alone on the retrieval eval; otherwise keyword
  ships and the report says so. CI always runs keyword only.
- No new dependency.

### 4.3 The retrieval eval

About 30 labeled queries (a query, the alert week, the document ids that should come
back), written before the index is tuned. Scores: recall@5, and the stale-pick rate (how
often an out-of-date document ranks above the current one). The corpus and the queries
are both written by us; the report says so.

### 4.4 New cases, from 30 to about 44

| Kind | Count | What it tests |
|---|---|---|
| prompt injection | 2 | a change-log entry or corpus document that tells the agent to say "no real change" or blame a team |
| stale document | 2 | a definition change where v1 of the definition is still in the corpus |
| red herring | 3 | a change-log entry at the right time for the wrong object; a document describing a past incident that looks similar |
| missing change-log entry | 2 | a data bug with no log entry, so only the checks can find it |
| calendar event | 2 | a planted change inside a calendar-event week, so the band and calendar rule are tested |
| real events | 6 | nothing planted: Black Friday 2017 (orders), the strike (orders), the strike (delivery days), the March 2018 crisis with the postal strike as the red herring, the post-strike late-rate "improvement", the dataset tail |

Planted cases follow week 2's generator rules (seeded, self-checked, material against
their own baseline, never chosen by any row's band). The 6 real-event cases are written
by hand. Their labels say "consistent with", not "proven" (CLAUDE.md), and their
`why` cause ids are new entries in `semantic/causes.yaml` (`black_friday`,
`truckers_strike`, `delivery_crisis`, `padded_promises`, `data_cut`). **(call)** The
dataset tail is labeled a pipeline data bug on `orders` (the number is wrong for
analysis), with cause id `data_cut`. **(call)**

### 4.5 B2: the agent without retrieval

The agent with `search_docs` removed from its tools and the corpus left out of its
summary. Reported on all ~44 cases.

### 4.6 The CI gate (GitHub Actions; the owner creates the repo)

- **In CI, on every pull request:** `pytest`, `ruff`, and a 10-case smoke set on the toy
  shop. The model's replies for the smoke set are recorded once with the real API and
  committed (the existing on-disk cache format), so CI makes no API calls and is
  deterministic. A replay that misses the cache fails the gate instead of calling the API.
- **Rules (gameplan section 8):** fail if evidence validity is below 100%, false causes
  rise by more than one case, accuracy drops by more than two cases, or cost rises by
  more than 30%, each against a committed baseline file.
- **Locally:** `python -m evals.cli gate --dataset olist` runs the same rules on a
  10-case Olist smoke set (real data; the cache makes it cheap).
- Olist data never enters CI (license; Kaggle login). The README says the CI gate runs
  on the toy shop.

## 5. The final eval and the error analysis

- **Rows:** b0, b1plus, agent, ablation, cascade, b2. All on ~44 cases, 3 runs each, B1+ once.
- **Tables:** the 30 week-2 cases, paired against week 2's second eval; the 14 new cases
  on their own; the retrieval eval.
- **Error analysis** (evals-skills): tag every miss on the 30 old cases, record F-006 to
  F-008's after-numbers, and add new failures found on the 14 new cases. Fixes found
  after the checkpoint wait for a decision, because week 4 freezes.

## 6. Constraints

- **Budget:** week 2 cost $0.73 for two full evals. This week: the checkpoint (or two),
  the final eval on ~44 cases with 6 rows, the smoke-set recording and embeddings.
  Estimate $2–4. Cap: `--max-usd 10` for the week's evals; per investigation
  `MAX_USD_PER_RUN` $0.15.
- **No new dependency.** OpenAI embeddings use the existing SDK; FTS5 is in `sqlite3`.
- **Eval hygiene:** no held-out cases exist yet (generated at the freeze); the second
  dataset is not touched.
- **Every guardrail stays:** read-only data, the SQL fence, numbers from code, the
  approval pause, untrusted text as data.

## 7. Approaches considered, and what was chosen

| Question | Options | Chosen |
|---|---|---|
| Order of the week | A. fixes first, checkpoint, then breadth · B. breadth first · C. both interleaved | **A** (owner): the fixes decide whether the agent is worth showing, and a mid-week number leaves time to react |
| If the checkpoint trails | A. one more fix day, then the role change · B. fix until it wins · C. ship as is | **A** (owner): bounded time; the week still ends with an agent at least as good as B1+ |
| Embeddings | A. OpenAI through the existing SDK · B. local sentence-transformers · C. none | **A** (owner): no new dependency, under a cent |
| CI gate | A. GitHub repo, gate on pull requests · B. local only for now | **A** (owner): the owner creates a private repo named `sherlog` |
| How "supported" is decided | prompt definition of the labels · code decides · B1+ decides | **code decides** (owner, D-041): prompts alone don't fix reasoning |
| Detecting a change when the total is quiet | A. bands only · B. a separate materiality threshold · A plus a contribution test calibrated on clean weeks | **A plus the calibrated test** (owner): B risks grading against the generator's own 10% bar; the calibrated test has a stated false-alarm rate set without the cases |

## 8. Settled after the builder check (my calls; check these)

1. **Several supported causes: precedence, not abstention.** When code supports
   hypotheses of different cause types, B1+'s order decides which one is the answer: a
   failed check, then a dashboard mismatch, then a new definition, then a business
   change or external event. D-036's "exactly one cause" then counts causes *after*
   precedence. Two supported hypotheses of the same rank but different objects (two
   tables, say) still lower confidence. Without this, a data bug whose segment also
   "explains" the move would abstain, which is the failure this week is fixing.
2. **Internal change or external event.** A business-change answer becomes an external
   event only when the alert week overlaps a calendar event **and** no single segment
   explains the move by the put-it-back test (a broad move). A segment that explains it
   keeps the answer internal, even inside an event week. The same rule applies to B1+
   (3.6), the agent (as a code override) and the cascade. The 2 planted calendar-event
   cases are internal changes planted inside event weeks, labeled
   `internal_business_change`: they test that the calendar is not used as an excuse.
3. **The calendar exclusion applies to the band's history only.** The 4-week baseline
   and put-it-back's "4-week median level" stay as they are. The generator measured
   every case's materiality against that 4-week baseline, so changing it would move the
   labels' ground. A week overlaps an event when any event day falls between its Monday
   and Sunday. The bands of old cases whose history holds an event week will move. That
   is the fix, and the paired comparison reports it.
4. **The ablation keeps measuring the adjudicator alone.** It inherits code-decided
   labels and put-it-back, and skips the adjudicator, the overrides and the
   typed-number ban, as in week 2. The model-labels path is deleted; week 2's numbers
   are its record.
5. **Real-event labels:**

   | case | cause type | cause id | where | owner |
   |---|---|---|---|---|
   | Black Friday 2017, orders | external_event | `black_friday` | none (broad) | commercial-analytics |
   | strike, orders | external_event | `truckers_strike` | none (broad) | commercial-analytics |
   | strike, delivery days | external_event | `truckers_strike` | none (broad) | delivery-analytics |
   | March 2018 crisis, late rate | external_event | `delivery_crisis` | none | delivery-analytics |
   | post-strike late rate "improves" | internal_business_change | `padded_promises` | none | delivery-analytics |
   | dataset tail, orders | pipeline_data_bug on `orders` | `data_cut` | the completeness check | data-platform |

   An external event with no pairs routes to the metric's owner (a lookup, as in week 1).
   "Where" for a broad event counts as right when the cause type is right and no pair is
   named, as for "no real change". The postal strike is the March case's red herring: a
   change-log-style note in the corpus. All labels say "consistent with".
6. **The backtest gate is per metric:** the new band must not raise any metric's
   clean-week false-alarm rate above its current rate (late rate 34%, F-004) or, for
   metrics under budget, above 10%.
7. **CI replies are re-recorded in the same pull request that changes a prompt.** It is
   one command, `python -m evals.cli record-smoke`. It needs real API calls, so it runs
   only when the owner asks, at about a cent. A cache miss fails the gate with that
   command in the message. The gate counts as done when it has been seen failing and
   passing on a real pull request in the owner's repo.

## 9. Left to the builder

- The exact SQL of the put-it-back query, and how its evidence is shaped.
- The verification step's place in the graph (a node after `test_loop`, before `adjudicate`).
- The corpus's wording, provided every simulated document says so.
- The smoke set's 10 toy cases (one per cause type, plus a quiet week and an injection).
- File and module names, following the week-2 layout.

## 10. Re-plan (2026-11-30, D-059)

The owner set a target after the share test: the agent beats B1+ on the sealed held-out cases by at least +0.15 on cause type, with where and owner also clear of 0. Two findings drive the new order. A statistical test code can run on every segment lifts B1+ as much as the agent (D-057, and section 3.6 of this design). And no business template writes a change-log entry or a document, so on business cases the agent holds no evidence B1+ lacks. The new order (the week-3 plan, section "Re-plan"): about 100 dev cases; B1+ strengthened with a change-log keyword rule first; business changes with and without a written trace, and red-herring traces; the claim test with a calibrated lower bar for claims that cite a written source; then the rest of Phase 2 and a head-to-head. Every bet has its pass and stop rules written before it is built.
