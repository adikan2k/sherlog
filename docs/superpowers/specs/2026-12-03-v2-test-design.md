# The v2 test: where a model should win — design

2026-12-03. The owner chose approach A ("the note decides"), with messy note writing borrowed
from approach C. First of three projects in order: this, then "rules first", then the
Mixpanel idea.

## Why

Two outside reviews (2026-12-03) found the weak spot in Sherlog's results: the model does not
earn its place. On the sealed held-out cases Sherlog scored 0.86 on the kind of cause against
0.85 for rules only; on the airline replay, 13 right against 15 with the model off. An
interviewer's first question will be "why keep the model at all?".

The old test barely let the model compete. Its only edge is reading change notes that the
keyword rule cannot read, but only 10 of the 40 held-out cases had a note, 4 were reworded,
and the statistics found the right segment in 3 of those 4 anyway (`docs/EVAL_REPORT.md`).

v2 asks the fair version of the question: **when the numbers alone point two ways and only a
messily written note settles it, does the model's reading beat the rules?** Run once, published
win or lose, in its own table beside v1.

## Goals

1. Fix F-027 (the model ruled out Southwest because a note explained it) in code, narrowly.
2. A new sealed set of 40 Olist cases, built for this question, with decoys so that "always
   trust the note" does not win.
3. A target written down before the run, and one run of every row.
4. Published: `docs/EVAL_REPORT.md` gains a v2 section; the site's scoreboard gains a v2 table.

## Non-goals

- Re-running the old held-out set or the second dataset (they stay run once).
- Any prompt change. The only agent change is the F-027 rule in code.
- New datasets, new metrics, new tools.

## Anti-goals (a failure even if it runs)

- **Rigging:** a set where trusting the note always wins. Decoys and quiet weeks are a third
  of the set for this reason.
- **Tuning on the sealed set:** nothing in the agent changes after the sealed cases exist.
- **Moving the target** after seeing a result, or hiding a loss.

## Constraints

- CLAUDE.md hard rules hold: numbers from code, read-only data, owners by lookup, eval
  hygiene, budget (`MAX_USD_PER_RUN`, cache every call, small model).
- The model can only win where code lets it: a data-bug label needs a failed check, a dashboard
  bug needs a mismatch, a definition change needs a new version, an external event needs a
  calendar entry (`agent/agent_classify.py`). So v2 families are business changes only; a note
  can decide *which segment* and *whether a supported cause is dropped*, not the cause type.
- Olist's usable weeks are nearly all used by dev and held-out cases (F-022). v2 cases may
  share weeks with them; this is disclosed, as before. v2 never reuses a held-out case's seed.
- D-050 history: "a passing test outranks the model's rule-out" was tried and undone, because
  on weeks inside the band it overturned right answers. The F-027 rule must not reopen that.

## Approaches considered

- **A. The note decides (chosen).** New cases where the data fits two stories and a messily
  written note picks the right one, plus decoys and quiet weeks. Tests exactly the claim.
- **B. Reword the old kind of case.** Cheapest, but the statistics already find the answer in
  those cases, so the model cannot win; the result would say nothing.
- **C. A chaotic, chat-style change log for every case.** Closest to real life, but right
  answers become hard to pin down objectively. Its messy writing is borrowed for A's notes.

## Part 1: the F-027 fix

**Diagnose first.** F-027's entry proposes the fix but the cause is not confirmed: `decide()` in
`agent/verdicts.py` already keeps a business hypothesis supported when its put-it-back test
passes, even after a model rule-out. The builder reads the saved `r002` record for 27 December
2022 and finds which check let the rule-out stand (likely the restore test never ran on the
hypothesis, or its timing check failed on the daily grain). The fix follows the diagnosis.

**The rule (as decided, to be fitted to the diagnosis):** a model rule-out of a business
hypothesis is refused by code when all hold: putting its segments back gives `explains`, the
total is outside its band, and no data check failed. The total-outside-band condition is what
keeps D-050's in-band failure closed. `decide()` already refuses a rule-out whose test passes,
so F-027's rule-out stood because some test failed (the timing check is the likely one).
*Builder check, my call:* **no existing check is loosened for weekly data.** If the diagnosis
shows a check that is wrong on the daily grain (for example the timing rule), the fix corrects
that check for daily data, and the paired dev re-run must show the weekly results unchanged by
it.

**The re-run, and its cost.** The fix is code only, so most dev cases replay saved model
replies. Where the fix fires, later steps (classify, draft) see different inputs and make fresh
calls; those are accepted and paid (*builder check, my call:* estimated under $1 for the dev
cases and the airline replay together, inside the overall cap below). Report which dev cases
change, before and after, as a paired re-run. Re-run the airline replay with the fix and report
it as "the day it was found, not a blind test".

**Keep-or-drop rule, written before the re-run** (*builder check, my call*): the fix is kept
only if, on the paired dev re-run, cases going right to wrong are no more than cases going wrong
to right, and no case family loses more than one run. Otherwise the fix is dropped and logged
as tried (as D-050 was), and v2 still runs, with "Sherlog v2" equal to v1. The decision is made
by this rule, not by looking at the numbers.

**Freeze.** After the fix is merged, the agent is frozen (tag `v2-freeze`) before any v2 case
or note exists.

## Part 2: the v2 set (40 cases, Olist)

Built only after the freeze. Four families:

| Family | Cases | What the data shows | What the note says | Right answer |
|---|---|---|---|---|
| Which segment | 16 | a drop planted in the overlap of two segments in different dimensions (e.g. orders from São Paulo sellers to São Paulo customers), so putting back *either* segment brings the total back | names one of the two, messily; which one is drawn from the case's seed | internal business change, the segment the note names, its dimension's owner |
| The note explains it | 10 | a clear drop in one segment, total outside its band | gives a reason for the drop ("sellers in the Paulista market paused shipping after the floods") | internal business change, that segment, its owner (the F-027 pattern) |
| Decoy note | 8 | a drop planted in one segment | names a *different* segment that did not move, messily | the planted segment from the data, not the note's |
| Quiet week, loud note | 6 | nothing planted, a quiet week | messily describes a big change to a big segment | no real change |

**Messy notes.** A new phrase file, `evals/datasets/olist_v2_phrases.yaml`, written before
generation and never changed after: Portuguese names, typos, nicknames, a note buried among
unrelated chatter, the date written loosely. The keyword rule must not read any of them (a
test checks every phrase, as for the existing paraphrases). Notes carry no structured hint:
their `object` names no dimension and their `team` is not the owner's.

**Materiality and self-checks** as for existing templates (D-025): planted changes are real
and visible against the week's own baseline. "Which segment" cases also check the ambiguity
(*builder check, my call*): the rules pick between equally good segments by size
(`agent/draft.py` prefers the smallest segment that explains), so the case's self-check
requires that putting back *each* of the two segments gives `explains`. Which of the two the
note names is drawn at random, so the rules, which cannot read the note, should be right about
half the time.

**Shake-out first.** The new templates are run on a small unsealed set with its own seeds
(about 8 cases, under `evals/cases/shakeout/`), visible, to check that they build and that
their labels are right. No agent change follows from the shake-out. *Test-validity rule,
builder check, my call:* if rules only name the note's segment in more than 6 of 8 "which
segment" shake-out cases, the family is not ambiguous and the template is redesigned before
sealing. That checks the test, not the agent, so it is allowed; the agent is not run on the
shake-out by anything but the rules.

**Sealing.** The sealed set is generated once, into `evals/cases/v2/`, from seeds written in
`evals/datasets/olist.yaml` before generation. A deny rule for `evals/cases/v2/**` is added to
`.claude/settings.json` (as for held-out and transfer) before generation; only scripts read it.

## Part 3: the run and the target

**Rows**, every one on the same 40 cases: rules only (B1+), single prompt (B0), Sherlog v1 (the
frozen pre-fix agent), Sherlog v2 (with the fix), and rules first then Sherlog v2 (the cascade).
Model rows run 3 times per case. v2 replays v1's saved replies up to the point the fix changes
something, then calls fresh; so v1 against v2 shows the fix and what follows from it.

**Target, written before generation** (into `docs/DECISIONS.md`):
- Primary: Sherlog v2 beats rules only on **owner correct** by at least **+0.10**, with a 95%
  interval that excludes 0. Owner is the score that matters to a user (the right team), and it
  differs between overlapping segments.
- Guard: Sherlog v2 is **wrong no more often than rules only** on the 14 decoy and quiet
  cases (*builder check, my call*: on a quiet case, wrong means naming any cause; on a decoy,
  wrong means naming the note's segment or its owner, or any segment other than the planted
  one). Today's `false_alarm` score counts only "no real change" cases, so this is a new score,
  added before generation.
- Reported, not targeted: kind of cause, where (top pick), v2 against v1, cost and time.

**Budget.** Estimated $2–3 for the v2 run (40 cases x 3 runs for the agent, plus B0 and the
cascade) and under $1 for the dev and airline re-runs; **hard cap $5 for the whole project**.
Approving this design approves that spend; each paid step still says its estimate before it
runs.

## Part 4: publishing

- `docs/EVAL_REPORT.md`: a v2 section with the table by family, the paired difference with its
  interval, the target met or missed in its first line, and what failed.
- `docs/FAILURES.md`: anything that broke, as usual. F-027's entry gets its outcome.
- Site: the scoreboard gains a "v2: where the model should win" table, exported from the
  report like the others, with plain names. Home page and README results updated only with
  numbers from the report.
- If the target is missed, the headline says so, as with v1.

## Left to the builder

- The diagnosis of F-027 and the exact code of the fix, within the rule above.
- How the four templates are built on the existing template machinery (`evals/templates/`),
  and which overlapping segment pairs qualify on Olist.
- The phrase file's contents, within the constraints above.
- Seeds, file names and the export code.
