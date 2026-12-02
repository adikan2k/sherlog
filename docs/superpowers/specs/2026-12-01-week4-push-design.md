# Week 4, part 1: the two-day push before the freeze

Approved by the owner on 2026-12-01 ("do the two-day push first"; "go with A then C").
After this push the agent is frozen and the held-out cases are generated and run once
(GAMEPLAN week 4, D-012).

## Why

On the dev cases the agent is level with B1+ on cause type: 0.81 against 0.82, a gap of −0.01
[−0.05, +0.03]. The owner wants it clearly ahead. D-059's target (+0.15 on held-out) stays
where it is, and is not lowered.

## What the error analysis found (week-3 final eval, runs saved after D-070)

The agent and B1+ almost always fail on the same cases, for the same reasons:

1. **14 business changes answered "no real change".** Every one stops at the gate in
   `something_happened`: the total is inside its normal band, and no segment is flagged.
   - **The 2017 bands are very wide.** Their history includes Olist's launch ramp-up. In
     dev-014, revenue fell 38%, and the band's low edge was −38.1%.
   - **The traced cases.** In 8 of them (dev-073, 074, 077, 087, 088, 098, 101, 109), the
     model named the right change-log entry and the right segment. Restoring that segment
     brought the total back. The named segment still scored 2.2–3.9 spreads, under
     `claim_k` (revenue 4.0, orders 3.5). dev-098 scored 3.89.
2. **3 quiet late-rate weeks answered "business change"** (dev-069, 072, 108). A small
   category's late rate wobbled and was flagged, while the total moved only 0.0003 to
   0.0006 points. Restoring the flagged segment does not bring the total closer to its
   baseline.
3. **Red herrings:** three partial misses, each 2 of 3 runs right.

B1+'s keyword rule links most of the same entries. It also links harmless ones ("terms
unchanged", "ran a customer survey") and misses paraphrases ("instalment plans on cards",
"mid-priced items").

## Approaches considered

- **A. A lower bar for the one lead the agent follows (chosen first).** The agent's edge is
  reading. It follows one written lead; B1+ tests every entry its keyword rule can link. A
  reader that tests fewer leads can afford a lower bar, for the same false-alarm rate.
  This is the only option that widens the gap for a reason the model supplies.
- **B. A growth-aware normal band (not chosen this week).** It would help both rows equally
  (up to about 6 cases each) and leave the gap unchanged. It is logged as a known weakness
  for later.
- **C. A flagged segment must account for the move (chosen second).** This is a pure code
  rule, so B1+ gets it too. It fixes up to 3 quiet weeks in both rows.

## A: the lead test

- **When it applies:** an `internal_business_change` hypothesis whose `source` is a
  business entry in the investigation's window (as in D-064's agent route) and that the
  model has not ruled out. Only **one lead per investigation** gets the lower bar: the first
  such hypothesis in the model's order, with at most `PAIRS_PER_ENTRY` (2) of its pairs.
- **What it requires, all of these:**
  1. the named segment's `claim_stat` (D-064) reaches `lead_k`, a new per-metric bar in
     `metrics.yaml`;
  2. putting the named segments back **closes at least half of the total's move**:
     `|restored_change| <= PART * |gap|`, with `PART = 0.5` from `agent/restore.py`;
  3. the timing rule passes (D-070).
- **What passing does:** the segment is marked `claim_flagged`, with the entry as
  `claim_source`. Every rule that counts a flag counts it, exactly as D-064's flags do. This
  also covers deferred minor M3: a no-change hypothesis cannot be supported while a lead
  test passes.
- **How `lead_k` is set:** by the backtest on untouched data, like `claim_k`.
  - On every clean week, each judged segment (5% share or more) is treated as if an entry
    named it.
  - A (week, segment) pair counts as a false alarm when conditions 1 and 2 both hold.
  - `lead_k` is the smallest k on the grid 2.0–8.0 with at most 10% of pairs flagged in
    every period.
  - The rate is per named segment, not per week, because the agent tests one lead. B1+
    tests every linked entry, which is why its `claim_k` keeps D-064's per-week rate.
  - The weeks behind every rate are reported alongside it. The plateau period has only 12
    weeks (deferred minor M5).
- **Where it lives:** in the verify step, next to `flag_sources` in `agent/claims.py`. The
  backtest goes in `evals/backtest.py`, with its result in
  `evals/results/lead_backtest_olist.md`.
- **The extra row:** `b1plus_lead` is B1+ with `lead_k` applied to every keyword-linked
  segment. It is reported beside B1+, and shows what the lower bar does without the
  model's reading. It is not the headline baseline.

## C: a flag must account for the move

- **Where it applies:** in `something_happened` (the agent) and in B1+'s classification.
  When the total is **inside** its band, a segment flag counts only if putting that segment
  back closes at least half of the total's move (the same `PART` test as in A).
- **Where it does not apply:** when the total is outside its band, nothing changes.
- **How B1+ gets it:** B1+ calls the same `restore` function for its flagged segments. That
  is code only, with no model call.

## Pass and stop rules (written before any code)

- **Pass rule for A** (on the dev set, agent against B1+):
  - the agent's cause type beats B1+'s by at least +0.04, the equivalent of 5 of the 8
    traced misses fixed;
  - no business, data, dashboard or definition case gets worse;
  - false alarms on quiet and red-herring weeks are at most B1+'s plus one case.
- **Stop rule for A:**
  - If the backtest gives no `lead_k` below a metric's `claim_k`, the lead test is off for
    that metric.
  - If the pass rule fails after one fix, the lead test is logged as tried, and stays off.
- **Pass rule for C:**
  - false alarms on quiet and red-herring weeks fall by at least 2 cases in both rows;
  - no business, data, dashboard or definition case gets worse in either row.
- **Stop rule for C:** if the pass rule fails after one fix, it is logged as tried, and
  stays off.

## Constraints

- **Code only, no model calls:** all tests and the backtest. Unit tests mock the model.
- **Budget:** one full dev eval at the end (about $2 on luna; replies are cached where
  prompts did not change), plus the no-cost rule rows.
- **Records:** decisions D-071 (A) and D-072 (C) are written before their code. Failures go
  in `FAILURES.md` with before/after numbers, and the walkthroughs in `GATES.md`.
- **Honesty:** everything here is found and tuned on dev, so the dev result after the push
  is optimistic. The held-out run decides.
- **Not in this push:** B, the B2 row, the embeddings comparison, the new trap cases, and
  M4 and M6. They come after the freeze, or are logged.

## Left to the builder

- the exact function names;
- whether the restore numbers for C are computed once and shared with A;
- the backtest's table layout.
