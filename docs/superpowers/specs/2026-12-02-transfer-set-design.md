# The transfer set: Sherlog on UCI Online Retail (design, 2026-12-02)

**Status:** for the owner's approval. Nothing is built until it is approved.
**Owner's choices so far (2026-12-02):** approach B (full parity, small set); the assistant
downloads and converts the raw file; the assistant may look at the schema and the clean
weekly totals, never at the transfer cases or their results before the one run.

## 1. Intent

Run the frozen agent (`freeze-week4`) on a dataset it was not built on, changing
configuration only, and report honestly what happens. The question, from the gameplan:
*does it work on data it was not built on?*

Two outputs matter equally:

1. **The transfer table:** every row's scores on about 15 sealed cases, run once.
2. **The forced-changes list:** every place where agent code had to change to run the new
   data at all. Each goes into `docs/FAILURES.md`. An empty list is a result; so is a long
   one.

## 2. Goals, non-goals, anti-goals

**Goals**
- A second dataset, `online_retail`, that loads, calibrates, generates cases and runs
  through the same commands as `olist`.
- Every kind of config the agent uses on Olist exists for it, so triage, routing and
  change-log reading are all exercised, not only the statistics.
- The cases are sealed and run once, like the Olist held-out set (D-073).
- The report is fixed before the run (section 9).

**Non-goals**
- Statistical claims. With about 15 cases an interval is about +/-0.25. The result is
  descriptive: does it run, where does it break, how do scores compare with Olist.
- Making the agent better. No agent change is made to improve a transfer score.
- Real-event cases, a wrong-date-column case, or anything by product category. The data has
  no documented events with figures, one date column, and no category.

**Anti-goals (these would make the result worthless)**
- Tuning anything after seeing a transfer case or score.
- Hand-picking thresholds. Every threshold comes from the same backtest command and the
  same rule as on Olist.
- Dropping a case after it was scored.
- Changing agent code quietly to make the new data fit.

## 3. What the data is (measured 2026-12-02, clean data only)

Source: UCI Machine Learning Repository, dataset 352, "Online Retail", donated by Daqing
Chen. Licence CC BY 4.0. One Excel file, `Online Retail.xlsx`, 23.7 MB. It is downloaded
into `data/raw/online_retail/` (git-ignored) and is never committed.

- **One table, 541,909 rows** (matches the published count). Columns: `InvoiceNo`,
  `StockCode`, `Description`, `Quantity`, `InvoiceDate`, `UnitPrice`, `CustomerID`,
  `Country`. One row is one line of an invoice.
- **Dates:** 2010-12-01 08:26 to 2011-12-09 12:50, stored as Excel day numbers. 53 calendar
  weeks; the first (4 days) and the last (5 days) are partial, and the week of 2010-12-27
  has no rows at all (the Christmas closure).
- **Volume:** 25,900 invoices; about 300 sale invoices a week, rising to 500-690 from
  October. Week-to-week swings of 20-40% are routine.
- **No trading on Saturdays:** most weeks have 6 days with data.
- **Cancellations:** 3,836 invoices start with `C` (credit notes, negative quantities).
  Three invoices start with `A` (bad-debt adjustments).
- **Rows that are not sales of goods:** postage and fees (`POST`, `DOT`, `M`, `D`, `S`,
  `BANK CHARGES`, `AMAZONFEE`, `CRUK`, `B`), 2,515 rows priced 0, 1,336 non-cancellation
  rows with a quantity of 0 or less (stock adjustments), 1,454 rows with no description.
- **Customer:** 135,080 rows have no `CustomerID` (16.5% of sales value, 7.2% of invoices).
- **Country:** 38 values. United Kingdom is 84.6% of sales value and 90.3% of invoices; no
  other country reaches 3%.
- **Basket value** (share of invoices / of value): under 100: 13.6% / 1.1%; 100-250:
  28.1% / 8.9%; 250-500: 33.6% / 22.2%; 500 and over: 24.7% / 67.8%.
- **Basket size**, lines per invoice (share of invoices / of value): 1-5: 22.5% / 13.8%;
  6-20: 39.7% / 29.0%; 21-50: 26.5% / 27.0%; 51 and over: 11.3% / 30.2%.

## 4. Constraints

- **Config-only for the agent.** Nothing under `agent/` changes unless the data cannot run
  without it. Then: the smallest change, test-first, a `FAILURES.md` entry, and proof that
  every Olist dev and held-out score is unchanged (re-run over the saved replies, $0).
- **Eval-harness changes are allowed** (`evals/`, `scripts/`, tests), as during the freeze.
- **Hygiene (the owner's ruling):** the assistant may read the raw schema and clean weekly
  totals and run the fixed backtests. It never opens `evals/cases/transfer/`, and reads no
  transfer score before the one run is complete.
- **Simulated context says so** wherever it appears. Nothing invented is presented as the
  retailer's.
- **No new Python dependency.** The Excel file is read with DuckDB's own `excel` extension,
  which DuckDB fetches once (approved by the owner with the download).
- **Budget:** the one run is capped at $1.50; expected about $0.50.
- CLAUDE.md as always: decision first, test-first, numbers from code, read-only data access.

## 5. Approaches considered

- **A. Minimal:** two metrics, business and data-bug cases only, no dashboards, traces or
  corpus. Half a day. Tests the statistics on new data, but not triage, routing or
  change-log reading, which is most of what Sherlog claims.
- **B. Full parity, small set (chosen by the owner):** every config piece, thresholds from
  the standard backtests, about 15 sealed cases with every family that fits, one run with
  all six rows. One and a half to two days.
- **C. Full parity, about 40 cases:** narrower intervals on paper, but only about 36 weeks
  can hold a case and many are too noisy to count as quiet, so cases would pile onto the
  same few weeks.

## 6. The design

### 6.1 Getting the data in

- `scripts/online_retail_to_csv.py`: reads `Online Retail.xlsx` with DuckDB's `excel`
  extension, every column as text, and writes `online_retail.csv` next to it. It converts
  the Excel day number to a timestamp (to the second) and writes quantity as an integer and
  price as a number. It changes no value and drops no row. It refuses to run if the row
  count is not 541,909.
- **It adds one column, `line_id`:** the row's position in the source file, 1 to 541,909.
  The raw file has no unique key (an invoice can list the same stock code twice), and
  without one the agent's duplicates check is skipped and the data-bug templates cannot
  run. A warehouse table would carry such a key. This is the one thing the CSV has that the
  Excel file does not, and the report says so.
- The existing loader (`agent.cli load --dataset online_retail`) then reads the CSV. The
  loader is not changed.
- `LICENSE-DATA.md` gains the download and convert steps. The licence line is already there.

### 6.2 Dataset config: `semantic/online_retail/dataset.yaml`

- **Table:** `invoice_lines`, the CSV as it is, with `expected_rows: 541909` and
  `primary_key: [line_id]`.
- **Usable weeks:** `data_start: 2011-01-03` (the first week after the Christmas closure)
  and `data_end: 2011-11-28` (the last full week). December 2010 is loaded but not used: the
  empty week of 2010-12-27 leaves a ratio metric with no value, and the weeks after it with
  no baseline. Starting after the gap keeps every week's history whole. The agent needs 16
  weeks of history, so the first week it can judge is 2011-04-25. That leaves 32 weeks, 28
  after the holiday weeks of 6.5 are taken out.
- **Views** (metrics read only from these):
  - `invoice_facts`: one row per invoice, cancellations included. Columns: the invoice, its
    date, whether it is a sale or a cancellation, and the four dimensions below.
  - `line_facts`: one row per sale line of goods, carrying its invoice's four dimensions.
- **What counts as a sale:** the invoice number is all digits, the quantity is above 0 and
  the price is above 0. An invoice with no such line is not a sale invoice. Postage lines
  (`POST`, `DOT`) count as revenue in version 1; the other non-goods codes do not.
- **Four dimensions,** the same four on both views, each an attribute of the invoice:
  - `market`: United Kingdom, Europe, or rest of world, from `Country`. The list of
    countries in "Europe" is written in the config.
  - `customer_type`: registered (has a `CustomerID`) or guest.
  - `basket_value`: the invoice's absolute goods value, in the four bands of section 3.
  - `basket_size`: the invoice's number of lines, in the four bands of section 3.
- **Pipeline (simulated):** one, `load_invoice_lines`, dated by `InvoiceDate`, with
  `UnitPrice` as its numeric column.
- **Aliases:** only what a person would really write (for example "UK", "Britain").

### 6.3 Metrics: `semantic/online_retail/metrics.yaml`

| Metric | Kind | Definition (version 1) |
|---|---|---|
| `invoices` | count | sale invoices in the week |
| `revenue` | sum | quantity x unit price over sale lines, postage included, in pounds |
| `cancellation_rate` | ratio | of the week's invoices, the share that are cancellations; change in points |

All three are dated by invoice date and cut by the four dimensions. Each metric's four
thresholds (`contrib_k`, `share_k`, `claim_k`, `lead_k`) are filled in from the backtests
(6.6), with the report file named beside each, as on Olist.

### 6.4 Simulated context

- `context/online_retail/owners.yaml` (hand-written, **simulated**): a team for each metric,
  the table, the pipeline, each dimension and the dashboards.
- `context/online_retail/changelog.jsonl` (**simulated**): harmless background entries from
  the existing `evals.cli changelog` command with a fixed seed.
- `context/online_retail/events.yaml` (**real** public UK dates, each a dated holiday):
  Easter 2011 (22-25 April), the royal wedding holiday (29 April), the May bank holidays
  (2 and 30 May) and the August bank holiday (29 August). Each entry names its source. No
  sales figure is quoted from outside. **The autumn rise is not an event:** an entry here
  takes its weeks out of the band's history and turns an unexplained move into "external
  event", which would swallow a third of the usable weeks. It is a trend, and the backtest's
  periods (6.5) report it separately.
- **`semantic/causes.yaml` is left as it is.** It is one file shared by every dataset, read
  by agent code, and its text reaches the model. Its ids fit the transfer templates
  (`unit_change`, `currency_changed`, `double_count_join` and so on), but its wording is
  Olist's ("reais to centavos") and it lists three Brazilian events. Editing it would change
  Olist's prompts; a per-dataset file would be an agent change. So the transfer run uses it
  unchanged, and the report notes that the cause list was written for Olist.
- `dashboards/online_retail/` (**simulated**): one saved query per metric, written from the
  raw table, equal to the official metric on untouched data (a test checks it).
- `corpus/online_retail/` : a table note for the table and each view, one note per calendar
  event, and three or four **simulated** incident write-ups, each saying so in its first line.
- `README.md` in each folder says what is simulated, as on Olist.

### 6.5 Eval config: `evals/datasets/online_retail.yaml` and its phrase bank

- **Excluded weeks:** every week an event of 6.4 touches (the weeks of 18 and 25 April, 2
  and 30 May, 29 August), as on Olist, and everything from 5 December 2011.
- **A fact is an invoice:** removing one removes all its lines.
- **Periods for the backtest:** steady (January to August 2011) and the autumn rise
  (September to November 2011).
- **Template targets,** only for the templates in the plan (6.7):
  - missing day and duplicate load (on the one pipeline); unit change on `UnitPrice`
    (pounds to pence, x100);
  - the double-count dashboard bug (lines counted as invoices);
  - the definition change: revenue reported in euros at a fixed 1.15 per pound. Postage
    excluded from revenue was the natural match for Olist's freight case, but postage is
    about 2.6% of revenue and the template keeps a case only if the reported number moves at
    least 10%, so it could never be drawn;
  - mix shift on `cancellation_rate`. Its tolerance (how far a segment's own rate may move
    and still count as unchanged) starts at Olist's 0.5 points. With segments of 20-100
    invoices that may be too tight to draw. If the shake-out (6.7) cannot draw one, it is
    raised to 1.0, then 2.0; if none draws at 2.0, the two mix-shift templates are dropped.
- **Phrase bank** (`online_retail_phrases.yaml`, **simulated**, eval-side only): how a
  change-log entry names each segment, with paraphrases the keyword rule must not be able to
  read (the existing test checks every one).

### 6.6 Calibration

Run the existing backtest commands on the clean data and copy each chosen threshold into
`metrics.yaml` exactly as the report prints it, including "off" where the rule finds no
value that fits. The reports are committed under `evals/results/`. The band constants in
agent code (for example the 4-spread segment band) are not per dataset and stay as they
are; that is part of what the transfer tests.

### 6.7 The cases

- **A new split, `transfer`:** cases go to `evals/cases/transfer/`, with ids `transfer-001`
  upward, so they cannot collide with Olist's held-out files. The generate and eval commands
  accept it. It is sealed like held-out: its own seed, generated once, the command prints
  only a count, and a deny rule in `.claude/settings.json` blocks the folder.
- **Seed:** 20261202, written here before any case exists.
- **The plan, 15 cases:**

| Family | Templates | Cases |
|---|---|---|
| business, no trace | segment drop 2, mix shift 1 | 3 |
| business, traced | segment drop traced 2, mix shift traced 1 | 3 |
| red herring | red-herring trace | 1 |
| quiet week | nothing happened | 2 |
| pipeline data bug | missing day, duplicate load, unit change | 3 |
| dashboard logic bug | double count | 1 |
| definition change | revenue reported in euros | 1 |
| injection | injection in the change log | 1 |

- **If a template cannot produce a case** within the redraw budget on this data, it is
  dropped from the plan, the drop is logged and reported, and the others stand. No template
  is swapped in after a failure. This rule is fixed now because held-out generation needed
  three fixes (F-022).
- Two-dimension and two-cause templates are left out: on about 300 invoices a week their
  draws rarely pass.

**The shake-out (for the owner to allow or refuse).** This dataset has no development
cases, so without a trial the first template draw and the first agent run on this data
would be the sealed ones, and a crash would be found mid-run. Proposed:

- **A second new split, `shakeout`:** not sealed, its own seed (20261203), one case per
  template in the plan, in `evals/cases/shakeout/`.
- **Crash-only.** The assistant may see two things: whether each template drew a case, and
  whether each row ran every case to the end (the run and error counts). It does not open
  the shake-out's eval report and reads no answer or score; a small script prints the
  counts and nothing else.
- **What it may change:** a crash or a template that cannot draw. An agent crash is a
  forced change (section 4). A template that cannot draw follows the rules above.
- **What it may not change:** anything because of how well a row did. Nobody knows how
  well any row did.
- **A sealed run that crashes or is interrupted may be run again,** as long as no transfer
  score was read. Replies are saved, so the second attempt gives the same answers.
- If the owner refuses the shake-out, generation and the run go ahead without it, and the
  rerun rule alone covers a crash.

### 6.8 The one run

Rows: B0, B1+, `b1plus_lead`, Adtributor, the agent, the cascade. Model rows run 3 times.
Agent frozen at `freeze-week4`, plus any forced change (section 4). Output:
`evals/results/transfer_online_retail.md`.

## 7. Risks, stated before the run

- **Noise.** Small weekly counts mean wide bands. Expect more "no real change" answers on
  real changes, and expect the calibration rule to switch some tests off.
- **Few quiet weeks.** Cases may share weeks, and a template may fail to draw (6.7's rule).
- **One giant segment.** With the UK at 85-90%, a change in the UK is nearly a change in the
  total, and Europe is the only other market big enough to judge.
- **A short history.** Starting after the Christmas gap leaves 28 weeks that can hold a
  case, and the backtests have the same 28 or so weeks to set thresholds from. A rule made
  for 80 weeks may switch more tests off on 28.
- **A cause list written for Olist** (6.4) reaches the model on every transfer case.
- **Bank-holiday days** look like missing data to the completeness check. Their weeks are
  excluded from planting; an alert on one would still be a fair false alarm to report.

## 8. What the owner decided, and what is the builder's call

**Decided by the owner:** approach B; the assistant downloads and converts; the hygiene
ruling; B1+ stays the headline baseline (D-073).

**For the owner to decide on reading this:** whether to allow the crash-only shake-out (6.7).

**The builder's calls, unless the owner objects on reading this:**
- three metrics and the four dimensions of 6.2;
- the definition of a sale, and postage inside revenue in version 1;
- the added `line_id` column (6.1);
- usable data starting on 2011-01-03, after the Christmas gap (6.2);
- holidays only in the event calendar; the autumn rise is not an event (6.4);
- the shared cause list left untouched (6.4);
- the definition-change case is the euro one, because postage is too small to draw (6.5);
- 15 cases in the mix of 6.7, and the drop rule;
- the `transfer` split and its seal;
- the six rows of the one run and the $1.50 cap.

**From the builder check (a fresh reviewer read this document against the code):** it
confirmed that one table, a ratio over invoices, the facts cascade, the targets and the
new splits all fit the existing config and harness without agent changes. Its five
questions led to the `line_id` column, the shake-out, the euro case, the note on the cause
list and the holiday-only calendar; its remark on the Christmas gap led to the later start.

**Left to the builder while building:** exact SQL of the views; team names; the wording of
corpus notes and change-log phrases; the list of European countries; test names.

## 9. The report, fixed before the run

- The same tables as held-out: the main table, paired differences (agent and cascade against
  B1+ and each other, on cause type, where, owner and triage), error kinds and triage
  (D-074), and by case family.
- A side-by-side of each row's cause type, where and owner on Olist held-out and on transfer.
- The forced-changes list, with a link to each `FAILURES.md` entry.
- The thresholds the calibration chose, and which tests it switched off.
- Any template dropped under 6.7's rule.
- A plain statement that 15 cases support no significance claim.
- It goes into `docs/EVAL_REPORT.md` as its own section, labelled "transfer set".

**Done when:** the dataset loads and calibrates from documented commands; 15 (or fewer,
with the drops reported) sealed cases exist; the one run is complete and committed
unopened before it is read; `EVAL_REPORT.md` has the transfer section; `FAILURES.md` has
every forced change; the full test suite and the smoke gate pass; every Olist score is
unchanged.
