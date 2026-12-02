# Daily grain: design

Status: for the owner's approval (2026-12-02), revised after a builder check; the owner's three
answers to its questions are folded in. First of the four projects in the airline
replay (REPLAY-BRIEF-2026-12-02; the owner's answers are recorded with Step 0's commit). This is
**v2 work**: it changes agent code after the week-4 freeze, so anything it produces is reported as
v2. Its acceptance test is that nothing weekly changes.

## 1. Intent

The replay feeds real airline data into Sherlog one day at a time and raises an alert when a
day's number moves. Sherlog today only understands weeks: every stage compares a Monday-to-Sunday
week with the four weeks before it. To investigate a single day it must understand days.

For a day, "normal" is the same weekday in earlier weeks (the brief): Friday 23 December 2022 is
compared with the median of the four Fridays before it, and its normal swing is learned from up
to 20 earlier Fridays. The step between compared periods stays seven days, which is what the
weekly code already does. What changes is how long a period is (one day, not seven), how it is
bucketed in SQL, and the few rules that look *inside* a week.

## 2. Goals, non-goals, anti-goals

**Goals**
- A dataset setting `grain: day | week` in `semantic/<dataset>/dataset.yaml`; `week` is the
  default and every existing dataset stays on it without editing its config.
- Every stage gives a correct answer on daily data: the band, the data checks, the dashboard
  check, the segment scan and its tests, attribution, the agent's tools, put-it-back, timing,
  verify, adjudicate, classify, draft and the report.
- The calibration backtest runs at daily grain, with a false-alarm budget of 5% of quiet days
  for a daily dataset (the owner, 2026-12-02), and chooses the band widths itself.
- The daily prompts are seen by the real model once, on toy data, before the replay (the
  owner, capped at $0.50), and kept as a smoke set the CI gate replays for free.

**Non-goals** (later projects, or never)
- The airline dataset's config, owners, calendar and documents (project 2, the replay).
- Planted daily cases and a daily eval set: the replay is scored against real events and written
  expectations; planted load faults come with the replayer.
- Hourly grain, or comparing a day with the day before (weekday mix makes that meaningless).
- Any change to how a weekly investigation behaves.

**Anti-goals: the work fails if any of these happen, even if daily works**
- A single byte of a weekly prompt changes (saved model replies would miss, the smoke gate would
  fail, and "Olist unchanged" could no longer be proven for free).
- A field is added to or renamed in a record the model sees (`Alert.week_start`,
  `BaselineResult.excluded_weeks`, tool summary keys such as `weeks`).
- A weekly score, a weekly saved record's numbers, or a weekly test expectation changes.
- A dataset name appears in agent code (`tests/test_hygiene.py`).

## 3. Constraints

- Numbers come from code; DuckDB read-only; the SQL guard on every query (`CLAUDE.md`).
- The model's cache key is a hash of model, system prompt, user prompt, response schema and run
  index (`agent/llm.py:113-118`). Response schemas include Pydantic class docstrings and field
  names, so those are prompt bytes too.
- Thresholds tuned on weekly data are not reused for daily data without a daily backtest.

## 4. Approaches

- **A. Grain as a dataset setting, with one small period helper threaded through the stages
  (chosen).** One code path to test and to explain in an interview; with `grain: week` every
  computation and every string is identical by construction.
- **B. A separate daily pipeline** (copies of the modules). Quicker to start; two code paths
  drift, and every fix is made twice.
- **C. Turn daily data into rolling seven-day windows** so the weekly code runs unchanged. No
  agent change, but an alert on 23 December would really be about 17 to 23 December, which blurs
  the day-by-day story the replay exists to show.

The owner left the how to Claude; A was chosen (2026-12-02).

## 5. The design

### 5.1 The period helper (`agent/period.py`, new)
A frozen object made once from the dataset's grain:
- `start(d)`: the period containing day `d` begins on: its Monday (week) or `d` itself (day).
- `length`: 7 days (week) or 1 day (day). `end(p) = p + length - 1 day`.
- `step`: always 7 days: the distance between a period and the ones it is compared with.
- `trunc`: the `date_trunc` unit, `'week'` or `'day'`.
- `text`: a map from a fixed set of keys to wording. The weekly entries are copied verbatim from
  today's strings (each listed in section 5.8), and a test pins them. The daily entries are free
  text, because daily has no saved replies.

It lives on the run context (`RunContext.period`), built from `DatasetConfig.grain`.

### 5.2 Config and input checks
- `DatasetConfig.grain: Literal["week", "day"] = "week"`.
- `data_start` and `data_end` must be Mondays only when the grain is week. For daily data,
  `data_end` is the last full day (today it means "the Monday of the last full week").
- `Alert.week_start` keeps its name and type. Its Monday validator moves out of the model, which
  cannot know the grain, into the places that build alerts from input: `check_request` (CLI and
  MCP server), the eval case loader, and the backtest. They check `period.start(d) == d`. The
  record tests that reject a Tuesday move to those callers; nothing else changes.
- The CLI and MCP messages say "a Monday" for week data and "a date" for day data.

### 5.3 Buckets and windows (class P in the inventory)
Every `date_trunc('week', …)` becomes `date_trunc(period.trunc, …)`, and every "+7 days" that
means *the end of a period* becomes `+ period.length`. Every "+7 days" that means *the previous
comparable period* stays `period.step`. Places: `metrics.py` (series and segment series),
`restore.py`, `validate.py` (`_days`, `_window`, duplicates), `reconcile.py`, `verify.py`,
`verdicts.py`, `summary.py`, `agent_classify.py`, `classify.py`, `changes.py`, `claims.py`,
`report.py`, `retrieve.py`, `tools.py` (changelog, search_docs). For daily data, the series
queries add `AND dayofweek(col) = <alert weekday>` where only one weekday is read, so a 24-week
history does not pull every day.

### 5.4 Four comparable periods, not 28 days (the inventory's bug 1)
Attribution (`attribute.py`) and the `mix_within` tool sum segments over the 28 contiguous days
before the alert and divide by four. That is the four previous weeks only when a period is a
week. The rule becomes "the sum over the four previous comparable periods": for weekly data it
keeps the single contiguous query (the same SQL, the same numbers); for daily data it reads the
four same weekdays.

### 5.4b Which four periods are "normal" (daily only; the owner's answer)
For week data, unchanged: the four periods immediately before the alert, whatever they held. For
day data, a period's baseline is the median of the four most recent same weekdays **that are not
in the event skip set** (5.5), each reaching back to the next earlier same weekday when one is
skipped. The reason: one storm day is a quarter of a four-value median, and in the replay's
window the storm's days would otherwise sit in most January baselines.
- One function on the period helper, `comparable(p, n, skip)`, returns those periods; the band's
  baseline, the scan's contribution and share history, put-it-back (`restore` and its segment
  restores), attribution, `mix_within` and the timing tool all use it, so every stage agrees on
  which days were normal. For week data it returns the four periods before `p` whatever the
  skip set holds: the weekly baseline has never skipped events, only the 20-period history has,
  and both stay exactly as they are (a test pins this).
- The band's 20-period history already skips events; it keeps its own list.
- It reaches back at most 20 same weekdays. With fewer than four clean days the answer is "too
  little history", as today when a period is missing, never a baseline of fewer values.
- The skip set is only the events the run's context holds. In the replay the context shows only
  events public by the clock's date (project 2), so an alert during the storm is judged against
  an unskipped normal and later alerts are not; that is correct, not hindsight.

### 5.5 Known events (bug 2)
`calendar.event_weeks` and the `skip` sets hold Mondays, so for a daily alert nothing is ever
left out of the baseline or history, silently. For day grain the skip set holds every event day
plus the seven days after it (the daily form of today's one-week buffer), and
`causes_rules.in_event_week` asks whether the alert day lies inside an event (no buffer).
Weekly behaviour is unchanged.

### 5.6 Rules that look inside a week (class I)
- **Timing** (the `timing` tool; `claims` and `verdicts` read its `first_low_day`): for week data,
  unchanged (each day of the alert week against the same weekday in earlier weeks). For day
  data: the alert day and the six days before it, each against the median of its own four
  same weekdays; `first_low_day` is the first of those below 80% of usual, as today. The summary
  keys stay the same, so `TIMING_DAYS = 2` keeps its meaning.
- **Completeness and time-of-day checks** (`validate.py`): the per-day checks already compare
  each day with the same weekday in earlier weeks and work unchanged on one day. The whole-week
  time-of-day check (`validate.py:261-279`) compares a week's spread of hours with a 28-day mix of
  all weekdays, against a bar tuned on weeks. For daily data it is not run, and the check list
  says so ("not applicable at daily grain") rather than reporting it as passed.
- **The comparison tool** (`compare_weeks`) snaps each date to its Monday; on daily data a date
  on another weekday raises a `KeyError` that crashes the loop. For daily data it accepts only
  dates on the alert's weekday and returns a tool error naming the allowed weekday. Separately,
  `call_tool` turns any `KeyError` into a tool error instead of a crash (this is a defect for
  weekly data too, but no weekly prompt or reply depends on it).
- **The dashboard** is named `<metric>_weekly` in code, owners files and simulated context. It
  becomes `<metric>_<period.text["dashboard_suffix"]>` (`weekly` / `daily`). A daily dataset ships
  dashboard SQL that buckets by day.

### 5.7 Names the model sees
Tool names (`compare_weeks`, `segment_history`, …), their argument fields (`weeks`, `days`) and
record fields (`week_start`, `excluded_weeks`, `n_history`) keep their names at both grains, so
the weekly schemas do not change. For daily data, the tool *descriptions* (prompt text) say what
the fields mean: "weeks" in `compare_weeks` is "dates on the alert's weekday"; `week_start` is
"the alert day". Renaming them for daily only would mean two registries; descriptions are enough.

### 5.8 Text: weekly strings verbatim, daily strings new
Every class-T string in the inventory is read from `period.text`. The weekly values are today's
strings, copied exactly; a test compares each weekly entry with the literal it replaced. The
prompt-facing ones are the most important: `summary.py` ("for the week of", "Calendar events in
this week", "4-week median", "from {n} past weeks", "this week"), `validate.py:278`,
`verdicts.py:129-131`, `reconcile.py` (dashboard name), the tool descriptions, `corpus.py:83`,
and `evals/b0.py:84`. Record and report text (`baseline.py:80`, `restore.py:164`,
`attribute.py:57-59`, `report.py`, `draft.py:127-128`, `metrics.py` evidence labels) follows the
same map.

### 5.9 Tuned constants
The per-metric bars (`contrib_k`, `share_k`, `claim_k`, `lead_k`) are already in each dataset's
`metrics.yaml` and are set for a daily dataset by its own daily backtest. Two global constants
were tuned on weekly data and matter most for noisier daily series: the band (`BAND_K = 3.0`)
and the scan band (`SCAN_BAND_K = 4.0`). Both become optional dataset settings that default to
today's values; a daily dataset sets them from its backtest. The other global constants stay in
code; the daily backtest reports whether any of them misbehaves, and that is logged, not tuned
silently.

### 5.10 The backtest at daily grain, with a chooser
`evals/backtest.py` and the shared helpers it uses (`templates/base.py` `simple_weeks`,
`simulate.py`, `recipes.py`, `phrases.py`) step through periods with `period.step`
and build alerts on `period.start`. For daily data the backtest walks every day of the quiet
window (each judged against its own weekday), so the false-alarm rate is per day. The budget is a dataset setting,
`false_alarm_budget`, default 0.10 (today's `K_BUDGET`, weekly unchanged); a daily dataset sets
0.05 (the owner's answer). Today's chooser picks only the per-metric bars; it gains the two band
widths (`BAND_K`, `SCAN_BAND_K`) for daily datasets: the smallest width whose quiet-day flag rate
is within the budget, searched over a fixed list written before the run, reported for every
value so the choice can be checked. Counting incidents rather than days is project 2.

### 5.11 Tests
- A daily toy fixture, `tests/fixtures/toy_daily`: the same toy raw data and views with
  `grain: day` and day-bucketed dashboards.
- Test-first, on the daily toy: a 70% one-day drop in one segment is found and attributed to it;
  the baseline is the median of the four same weekdays; a Monday's baseline ignores the
  Tuesdays; known event days and their seven-day buffer are skipped; timing names the right
  first low day; attribution uses the four same weekdays (the pre-fix code fails this test);
  `compare_weeks` with an off-weekday date returns a tool error; a non-Monday daily alert is
  accepted and a non-Monday weekly alert is still refused; the whole-week time-of-day check is
  reported as not applicable.
- A test that each weekly `period.text` entry equals the literal string it replaced.
- `comparable()` on the daily toy with a planted event: the event's weekday is skipped and the
  next earlier same weekday is used in the baseline, scan, put-it-back, attribution and timing;
  with fewer than four clean days the answer is "too little history"; on week data the result
  equals today's four periods, whatever the skip set.
- A daily alert inside a known event is judged without skipping its own event (5.4b's last
  point), with a test for the band's history skip list both ways.

### 5.12 A real-model check of the daily prompts (the owner's answer)
Every daily prompt is new text with no saved replies. After the daily stages pass their tests
with the mocked client, about ten daily toy cases run once on the real model (`gpt-6-luna`, the
default), with `SHERLOG_ALLOW_API=1` on that one command and `MAX_USD` set to $0.50 as a hard
cap; the expected cost is under $0.10 and the actual figure is logged. The replies are saved and
kept as a daily smoke set the CI gate replays for free. The cost and the result are recorded in
`docs/BUILD_LOG.md`. Judgement of quality is by reading the ten reports and by code checks, not
by a tuned target: this is a check that the daily prompts work, not a score.

## 6. Acceptance (all five, before anything daily is used in the replay)
1. The full test suite passes with no weekly test expectation changed (the Monday-validation
   tests move to the alert builders; that move is the only edit to existing tests).
2. The smoke gate passes on its recorded replies: a changed weekly prompt byte fails it.
3. The development eval, re-run from the saved model replies, gives every score identical to
   `evals/results/week4_push_final.md`, for $0 (any missed reply means a prompt changed, which
   fails the acceptance). Held-out and transfer cases are not re-run.
   Today the eval's model client calls the API when a reply is missing (`agent/llm.py:192`), so
   a changed prompt would cost money quietly instead of failing. The eval gains a `--cache-only`
   mode (eval side, built first, test-first): the client is given a stand-in for the API that
   raises on any call, a missed reply is counted as an error, and nothing is sent. The acceptance
   run uses it and must report zero errors.
4. The hygiene test passes.
5. The daily smoke set passes in the gate, and its recorded spend is at most $0.50.
Before any daily change, the cache-only acceptance (3) is run once on the current code, because
agent code has changed slightly since `freeze-week4`; if that run is not clean, the daily work
does not start until it is understood.

## 7. Decisions recorded with this design
A decision entry (D-080, daily grain) before any code, with the alternatives above and
"revisit if a dataset needs hourly grain". The Step 0 entry (D-079) carries the owner's answers
to the replay brief.

## 8. Left to the builder
Where the time-of-day "not applicable at daily grain" note goes in the check record (the check's
detail text is enough; no new field). The order of the refactor; whether `period.text` is a dict or small dataclass; the exact daily
wording of each text entry; how the daily toy fixture's dashboards are written; whether the
weekday filter in 5.3 is applied in every daily series query or only in the long ones.

## 9. Size
About five days: the period helper and config (half a day), buckets and windows (one
day), the four bugs and the inside-a-week rules (one day), text and tool descriptions (half a
day), the daily toy fixture and tests throughout, then the acceptance runs.
