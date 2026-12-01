# Sherlog — Gameplan

*An on-call business analyst agent. "Sherlog" = Sherlock + log: a detective that works through an investigation log.*
*Written Nov 29, 2026; updated the same day: cause types and owner routing added (section 4); the MCP server and a second dataset moved from stretch into the core plan; a correction-to-test loop, an analyst review and a Dockerfile added; website design chosen (section 11). Sources are listed at the bottom.*

## 1. The one-paragraph pitch

When a business number moves ("orders down 38% this week"), Sherlog investigates by itself. Its first question is the one every analyst asks: **is the number wrong, or is the number right and the business changed?** It checks the data pipeline, the dashboard's own query, and the metric's definition before it looks for a business cause. It then runs a classic statistics method to find which segments moved, reads the company's metric definitions, change log and event calendar, lists a few possible causes, and tests each one with read-only SQL. It writes a one-page report in which every number comes from a query that was re-run and checked. The report names the type of cause and **the team that owns it**, with the evidence that team needs. If the evidence is weak, it says "I don't know." A person approves the report before it is sent.

**The positioning line for interviews:**
> "The idea isn't new. I reviewed the existing projects and papers, listed where they fall short, and built the version that measures itself honestly."

## 2. Prior-art review: what others did, and what we do differently

This table becomes `docs/PRIOR_ART.md` in the repo. It is written before any code.

| Prior work | What it did well | Where it falls short | What this project does instead |
|---|---|---|---|
| **WhyChain** (hackathon 2026, same Olist data) | Code computes the numbers, not the model. Re-runs cited queries. Found the March 2018 delivery crisis and ruled out a postal strike as a red herring. Human approval, traces. | 18 questions, each run once. Scoring is keyword matching (the author calls it crude). No comparison against simpler baselines. No confidence intervals. No dollar cost. Checks for prompt injection but reports no attack tests. One model provider. | About 44 cases, each run 3 times. Structured scoring (segment match, not keywords). Three baselines. Confidence intervals. Cost per investigation. Injection attack cases with reported results. A held-out set. |
| **Sumit99589/whydunit** (hackathon 2026) | Strong statistics (Shapley attribution, bootstrap intervals). "No proof, no finding" rule. Verdicts include "no real drop" and "measurement problem." | All data is synthetic. Published results are from the mode with no LLM calls. No LLM-only baseline. Abstention tested on 2 cases. No mix-shift trap. No injection tests. Per the research report, its live demo logged repeated "demo is down" issues for a month. | Real data plus real events. Results reported for the actual agent. Four or more "no real anomaly" cases. Mix-shift trap cases. A public demo that cannot go down (static replay of recorded runs). |
| **"Why Do AI Agents Systematically Fail at Cloud RCA?"** (arXiv 2602.09937, 2026) | Measured failure types across five models on the full OpenRCA benchmark. | Found hallucinated interpretation in 71.2% of runs, incomplete exploration in 63.9%, and symptom-mistaken-for-cause in 39.9%, at similar rates for every model. Concluded prompt changes alone cannot fix this. | Fix it in the architecture, not the prompt: numbers come only from code; an adjudicator re-runs every cited query; the top-ranked segments must be tested or explicitly dismissed; timing must fit before a cause is accepted. |
| **OpenRCA 2.0** | Named "ungrounded diagnosis": right answer, no verified evidence behind it. | — | "Evidence validity" is a metric. Target is 100%. Anything less blocks a merge. |
| **Amplitude's analytics-agent evaluation** (Feb 2026) | Published a task framework. Says a good diagnostic answer states when no clear root cause can be found. | Self-scored on a closed test set. | Open case files anyone can re-run. Abstention is a scored requirement. |
| **Classical attribution methods** (Adtributor, Squeeze, RiskLoc) | Fast, deterministic, well studied. | Adtributor assumes the cause sits in one dimension. None can read a metric definition or an event calendar. | Use an Adtributor-style ranker as a tool the agent calls, and also as a baseline the agent must beat. |
| **Generic LangGraph RCA portfolio repos** | Read-only SQL guards, human approval, CI gates. | Mostly server/infra incidents. Few use real events or classical baselines. | Business metrics, real events, classical baseline. |
| **All of the above, on ownership** | WhyChain and whydunit both propose actions or fixes. | Going by their READMEs, neither scores whether a problem was sent to the right team, and neither covers dashboard-logic bugs or unit/currency changes. | Cause-type and owner routing are scored metrics (section 4). |

**Lessons from my own earlier projects** (worth saying out loud in interviews):
- Projects built fast with a coding agent are hard to explain later. → Each decision goes in `DECISIONS.md` before the code exists, and I explain each module back before it merges.
- Projects with a big first milestone get dropped. → A thin end-to-end run on one case works by day 3.
- A demo that depends on live services breaks. → Public demo is a replay of saved runs.

## 3. Five design rules

1. **Numbers come from code.** The model plans and explains. It never produces a figure that reaches the report.
2. **Classical vs. agent, head to head.** The statistics-only baseline is scored on the same cases. If it wins a category, the report says so.
3. **Traps on purpose.** Mix-shift, red herrings, data glitches, changed metric definitions, prompt injection, and "nothing actually happened."
4. **"I don't know" is a valid answer.** Confidence is computed from the evidence, not from the model's own opinion of itself.
5. **Every claim is re-run.** The adjudicator executes each cited query again and compares the numbers.

## 4. Cause types and owner routing

A metric can move for reasons that have nothing to do with customers. The report's first line says which kind of cause it is, because that decides who acts and how urgently.

| Cause type | Is the number wrong? | Example | Routed to |
|---|---|---|---|
| **Pipeline / data bug** | Yes | A day of data missing; rows loaded twice; a value cut off by a type conversion; amounts switched from reais to centavos (a 100x jump) | Data engineering: the owner of that table or pipeline |
| **Dashboard logic bug** | Yes | A dropped filter (cancelled orders now counted); a join that double-counts; the wrong date column | The dashboard's owner (analyst / BI) |
| **Definition or business-logic change** | No, it means something new | Revenue now excludes freight; reporting currency changed; an "active" rule was redefined | The metric's owner (e.g., Finance), plus a note for dashboard readers |
| **Internal business change** | No | A promotion, a price change, a large seller leaving | The team that owns that area (Marketing, Operations, Marketplace) |
| **External event** | No | A strike, a holiday | Operations and leadership, for information |
| **No real change** | No | Normal week-to-week noise | Nobody; the alert is closed |

**How routing works**
- **It is a lookup, not a guess.** An `owners.yaml` file lists who owns each metric, table, pipeline and dashboard, the way a data catalog does. The agent determines the cause type and the affected object; code looks up the owner.
- **Three checks run before any business hypothesis:**
  1. *What changed recently?* The agent searches a change log (pipeline deploys, schema changes, definition changes, dashboard edits).
  2. *Is the data healthy?* Row counts, load times, duplicates, value ranges, units.
  3. *Does the dashboard agree with the definition?* The agent computes the metric from the official definition and from the dashboard's saved query. If they differ, the dashboard logic is the suspect.
- **The report's routing block:** cause type; wrong number or new reality; who to contact and why; the evidence to send them; what they should check first.
- **When unsure,** it names two candidate owners and what each should check, instead of picking one confidently.

**What is simulated:** Olist has no pipeline logs or dashboards, so the project adds a small, documented "company context": the change log, a pipeline run log, `owners.yaml`, and dashboard queries stored as versioned SQL views. Real BI tools (Power BI / DAX) are out of scope; saved SQL views stand in for them. Say this plainly in the README.

## 5. How it works

```
Alert (CLI / webhook)
 1. Intake        parse metric, window, direction; load the metric definition
 2. What changed  search the change log around the alert date
 3. Validate      is the data healthy? missing days, duplicates, units, ranges
 4. Reconcile     official definition vs. the dashboard's saved query
                  -> steps 2-4 may end the run with "the number is wrong: ..."
 5. Retrieve      metric definitions (versioned), table notes, event calendar,
                  past incident write-ups  (keyword + meaning search, date filters)
 6. Attribute     code: volume vs. rate, mix vs. within-segment, ranked segments
 7. Hypothesize   model proposes up to 5 causes, each with a SQL test plan
 8. Test loop     write SQL -> safety check -> read-only DuckDB -> verdict
                  hard caps on steps, queries, tokens, time
 9. Adjudicate    code re-runs every cited query; numbers must match;
                  mix-shift check required before blaming a segment;
                  compute confidence -> abstain if low
10. Classify      cause type; code looks up the owner in owners.yaml
11. Draft         one page: cause type, cause(s) and share, ruled-out causes,
                  SQL evidence, routing block
12. Approve       human approves / edits / rejects (run can pause and resume);
                  every edit or rejection is saved as a new labeled test case
13. Deliver       post to the owning team's channel (mock Slack) and file the
                  report as a past incident
```

## 6. Stack, with the "why" for each

| Layer | Choice | Why |
|---|---|---|
| Orchestration | LangGraph | Needs explicit state, bounded loops, a pause for approval, and checkpoints to replay a run. Honest note: a 300-line plain loop would also work; LangGraph earns its place through pause/resume and replay. |
| Database | DuckDB, opened read-only | No server to run. Read-only is enforced by the connection, not by a prompt. |
| Metric definitions | Simple YAML file | Versioned definitions make the "definition changed" trap possible. dbt MetricFlow is the production path, too heavy for 4 weeks. |
| Ownership map | `owners.yaml` + a change log (markdown/JSONL) | Routing is a lookup, so it is testable and never invented by the model. A data catalog (DataHub, OpenMetadata) is the production path. |
| SQL safety | sqlglot | Parses the query and rejects anything that isn't a single SELECT on allowed tables. |
| Retrieval | SQLite FTS5 (keyword) + small embedding model, fused | Small corpus. Keyword search matters because column and metric names must match exactly. No vector database needed. |
| Model | Small OpenAI model for most calls; larger one only for a final comparison | Budget, and it gives a measured answer to "was the bigger model worth it?" |
| Tracing | Langfuse or Arize Phoenix (local), plus a JSONL trace per run | Tokens, time and cost per step. JSONL lets tests replay runs. |
| Evals | Custom pytest harness | Scoring is structured (did it name the right segment?), which generic RAG eval libraries don't do. |
| Reliability | tenacity: backoff with jitter, timeouts, a rate limiter | Direct answer to the rate-limit question. |
| Interfaces | CLI + FastAPI webhook + Streamlit viewer for development | Enough to demo. |
| MCP server | Official MCP Python SDK; tools `list_metrics`, `investigate_alert`, `get_case` | Lets any MCP client (Claude, Cursor) start an investigation in plain language. It is a thin wrapper over the same graph, so it adds no new logic to test. Reports come back marked "pending approval"; the human gate is not bypassed. Caller input is treated as untrusted. |
| Public demo | Live website on Vercel (Next.js) that replays saved investigations step by step | Public URL anyone can open. Replays recorded runs, so it cannot go down, costs nothing per visitor, and exposes no API key. Fresh runs happen locally or in an interview. A capped "run it live" button is optional later; it needs a hosted backend and spends API credits. |
| Packaging | Dockerfile + docker-compose | One command to run the whole thing; a concrete answer to "how would you deploy this?" |

## 7. Data

- **Base:** Olist, about 99,000 real orders (Brazil, Jan 2017–Aug 2018). License CC BY-NC-SA 4.0: attribute it, non-commercial only, share derived data under the same license. Code under MIT, data notes in a separate LICENSE-DATA file. Don't commit the CSVs; add a download script.
- **Planted cases (about 36):** `inject.py` applies seeded, documented changes to a copy of the database, one file per case. Data-bug cases also write a matching (or deliberately missing) change-log entry.
- **Simulated company context:** change log, pipeline run log, `owners.yaml`, and dashboard queries as versioned SQL views (see section 4).
- **Real events (6), nothing planted:**

| Event | What the data shows (per independent analyses) | Tests |
|---|---|---|
| Black Friday, Nov 24, 2017 | 1,166 orders vs. 498 on the month's next-best day (reproduced by Sherlog, 2026-11-29: 1,166 and 499) | Recognizes a known calendar event instead of hunting for a bug |
| Truckers' strike, from May 21, 2018 | Orders down 32.5% in São Paulo and 57.6% elsewhere (strike week against the median of the four weeks before); late rate 3.3 times the week before (computed by Sherlog, 2026-11-29; the outside analyses quoted 38%, 54% and "doubled") | Drop with a geographic pattern (two cases: orders, delivery days) |
| March 2018 delivery crisis | 19.0% of March 2018 purchases delivered late (13.1% of March deliveries) vs. 4.3% across 2017 deliveries (computed by Sherlog, 2026-11-29; the quoted 19.0% is by purchase date, the quoted 5.6% "normal" did not reproduce); a postal strike that month doesn't fit the timing | Red herring |
| Post-strike "late rate collapse" | Late rate looks better because delivery promises were padded | A metric that improves while reality got worse |
| Dataset tail, Aug–Oct 2018 | Volume fades because of how the data was cut | Says "data completeness," not a business cause |

Real-event causes are labeled "consistent with," not "proven." The evidence is timing and geography.

**Second dataset (transfer test): UCI Online Retail.** A UK online retailer, about 540,000 invoice rows, Dec 2010–Dec 2011, license CC BY 4.0. Different schema, country and product dimensions.
- **The rule:** the agent's code does not change. Only configuration is written for the new data: a metrics file, an owners file, table notes and a short change log.
- **Cases:** about 10 planted (one or two per cause type) plus the December holiday season as a real event, if it is visible in the data (to verify).
- **Never tuned on.** It is run once, after the Olist work is frozen. Any code change it forces is logged in `FAILURES.md` as a generality failure.

## 8. Evals

**Case mix (about 44):** single-segment drop 5 · two-dimension combo 3 · two causes at once 3 · mix-shift trap 4 · pipeline/data bug 6 · dashboard logic bug 3 · definition or business-logic change 3 · calendar event 2 · red herring 3 · no real anomaly 4 · prompt injection 2 · real events 6. About 10 cases are held out and never looked at while iterating.

- *Pipeline/data bugs:* missing day, duplicate load, type truncation, unit change (100x), timezone shift, partial day.
- *Dashboard logic bugs:* dropped filter, double-counting join, wrong date column.
- *Definition changes:* freight excluded from revenue, order-status rule changed, reporting currency changed.

Every case is labeled with `cause_type` and `owner` as well as the cause itself.

**Re-plan (2026-11-30, D-059):** the dev set grows to about 100 cases (new seeds for the same templates), and business changes come in two kinds: half leave a written trace (a change-log entry or a launch note in plain words), half do not, plus red-herring traces that point at a segment that did not move. Before any of it is built, B1+ gains a keyword rule over the change log, so the agent is measured against the strongest rule-based baseline code can be. **Headline target, fixed in advance:** on the sealed held-out cases the agent beats B1+ by at least +0.15 on cause type (interval excluding 0), and its intervals on where and owner exclude 0. Results are reported per case family. If the target is missed, the result is published as it is.

**Transfer set (about 10 more cases, second dataset):** scored with the same metrics and reported in its own table, next to the Olist results. The headline question it answers: *does it work on data it was not built on?*

**Metrics**
- Root-cause accuracy (top 1 and top 3)
- **Cause-type accuracy**, with a confusion table (which types get mistaken for which)
- **Routing accuracy**: did the report name the right owner? The costly errors are counted separately: a data bug reported as a business change, and a real business change reported as a data bug.
- **False-cause rate**: confident wrong answers. The trust metric.
- **Evidence validity**: share of cited numbers that re-run and match. Target 100%.
- Abstention: correct "I don't know"s, and how often it gives up on answerable cases
- Share error for multi-cause cases
- Steps, SQL count, cost per investigation, latency (median and p95)
- Retrieval: recall@5 on about 30 labeled queries; how often a stale document is picked

**Baselines**
- B0: one prompt with the schema and a summary table
- B1: statistics only, no model
- B2: agent without retrieval
- B3: full agent
- Ablations: no adjudicator; no mix-shift check

**Statistics:** 3 runs per case, bootstrap 95% confidence intervals, paired comparison of B3 against each baseline. With about 44 cases the interval is roughly ±13–15 points. Say so, and only claim differences that clear it.

**Regression gate (GitHub Actions):** a 10-case smoke set on every pull request. Fails if evidence validity drops below 100%, false causes rise by more than one case, accuracy drops by more than two cases, or cost rises more than 30%. Only deterministic scorers in the gate.

**Correction loop:** when the approver edits or rejects a report, the run, the correction and the reason are saved as a new case file under `evals/cases/from_review/`. A person confirms the label before it joins the test set. Every mistake a human catches becomes a permanent test.

**Analyst review (people, not code):** three to five analysts each read about 10 finished reports and answer one question: "Would you send this to your manager as is?" (yes / with edits / no, plus one line why). Reported as a simple table with the reasons. It measures what the automatic scores cannot: whether the report is useful to a person. Small sample, friendly reviewers; say so.

**LLM judge:** used only for report readability. Hand-label 30 reports, report agreement (percent and Cohen's kappa). If kappa is under about 0.6, don't use the judge for decisions.

## 9. Failure modes to document (`FAILURES.md`)

Each entry: what broke, how it was found, the fix, before/after numbers.

| Failure | How it is caught | Fix |
|---|---|---|
| Made-up interpretation of results | Adjudicator: claimed numbers differ from re-run | Numbers from code only |
| Stopped exploring too early | Top-ranked segments left untested in the trace | Coverage rule: test or dismiss the top 3 |
| First plausible story accepted | Red-herring cases | Timing and size must fit |
| Mix-shift blamed on a segment | Mix-shift cases | Mix vs. within-segment check required |
| Data glitch read as business cause | Data-quality cases | Change-log, health and reconcile checks run first |
| Real business change reported as a data bug | Real-event and calendar cases | A data-bug verdict needs direct evidence (failed check or change-log entry), not just a strange number |
| Sent to the wrong team | Routing accuracy; confusion table | Owner comes from `owners.yaml`; two candidates named when unsure |
| Change log is incomplete (a change nobody wrote down) | Cases with the log entry deliberately missing | Health and reconcile checks do not depend on the log |
| Stale or conflicting documents | Definition-change cases | Validity-date filters; conflicts shown in the report |
| Prompt injection in review text or docs | Injection cases | Retrieved text treated as quoted data; tools are read-only anyway |
| Unsafe or expensive SQL | sqlglot rejections, timeouts | Allowlist, LIMIT, timeout, query budget |
| Looping | Step cap hit; repeated query hash | Hard caps; duplicate detector; forced adjudication |
| Overconfidence / giving up too often | False-cause rate; over-abstention rate | Threshold tuned on the development split only |
| Rate limits | 429s in traces | Backoff with jitter; resumable checkpoints |
| Tuning to the test | Gap between development and held-out results | Held-out set touched only at milestones |
| Works on one dataset only | Gap between Olist and transfer-set results; code changes the second dataset forces | Dataset-specific details live in config files, not in agent code |

## 10. The 3-minute demo

1. **Alert:** "Orders down sharply, week of May 20, 2018."
2. **Investigation replay:** validation passes → segments ranked → five hypotheses appear → each gets stamped *supported* or *ruled out* with its SQL.
3. **Report:** "Consistent with the national truckers' strike: drop is larger outside São Paulo; delivery times doubled." Click a number to see the query behind it.
4. **Approve:** one click; the report posts to a mock Slack channel.
5. **The 100x jump:** revenue shows about a hundred times its usual size. The agent finds no sales boom: a pipeline change switched amounts from reais to centavos. Verdict: *the number is wrong*, routed to data engineering with the change-log entry and the query that proves it.
6. **The trap:** March 2018. A postal strike is the obvious story. The agent rules it out because lateness was already high before it began.
7. **From another tool:** in Claude or Cursor, type "why did orders drop the week of May 20, 2018?" The MCP server runs the same investigation and returns the draft report.
8. **The scoreboard:** agent vs. statistics-only vs. single prompt, with intervals, cost per investigation, the transfer-set table, and the failure log.

Close with one honest limit: "With about 44 cases the intervals are wide, so here is what I do and don't claim."

## 11. The live website (design chosen: direction D)

Hosted on Vercel. It replays saved investigations step by step. Mockups of all four directions explored are on the design canvas: https://claude.ai/artifact/Jo898hutM7We4iUp1FxfSP (D is the chosen one).

**Look**
- Dark ground (#0B0D10), light text, one amber accent (#FFB020). No gradients, no 3D.
- Type: Archivo (condensed, heavy) for the giant number and big headings; Inter for body; JetBrains Mono for labels, the log and data.

**Page, top to bottom**
1. Nav, then the giant metric change ("−38%") with a one-line summary and two buttons (replay, open report).
2. The graph of the metric with the event marked, beside the investigation log.
3. The suspects as a large list: each wrong theory struck through with the reason beside it; the surviving one in amber.
4. The verdict (cause type; wrong number or new reality) and the routing block with the approve button.
5. Scoreboard strip. Separate pages: all cases, scoreboard, "what it gets wrong" (the failure log), architecture.

**Motion: four animations, each tied to a step of the story**
- The number counts down on load.
- The graph line draws itself; the dip pulses once.
- The log types out line by line.
- On scroll, a line strikes through each wrong theory; the last one turns amber.
- Respect the reduced-motion setting; everything must read fine with motion off.

**Build tools**
| Tool | Role |
|---|---|
| Next.js + Tailwind + shadcn/ui | The site |
| Motion (Framer Motion) | Interface animation |
| anime.js v4 | The graph line drawing and scroll-linked strike-through |
| Magic UI, React Bits | Ready-made pieces (number counter, text reveal), added sparingly through their MCP / shadcn registry |
| emilkowalski/skills | Animation craft rules for Claude Code (`npx skills@latest add emilkowalski/skills`) |
| impeccable | Design review; catches generic AI-site patterns (`/plugin marketplace add pbakaus/impeccable`) |
| Playwright MCP | Check the site at phone and desktop widths (`npx @playwright/mcp@latest`) |

**Skip:** three.js and shaders, taste-skill, genjutsu, ui-ux-pro-max (overlap with the two skills above), paid template libraries.

**Real data only.** The mockup's graph is a sketch. The built site draws the graph, the log and every number from the saved run files.

## 12. Five-week build plan

**Week 1: data and the deterministic core**
- Day 1: write `PRIOR_ART.md` and the first `DECISIONS.md` entries. Load Olist into DuckDB.
- Day 3: one planted case runs end to end from the CLI using statistics only.
- Then: YAML metric definitions (4 metrics, about 8 dimensions), `owners.yaml`, the change log and pipeline run log, validation stage, attribution engine with unit tests, `inject.py`, first 15 planted cases (including 3 data bugs), reproduce the Black Friday and strike numbers.
- Done when: B1 is scored on the first cases.

**Week 2: the agent and its guardrails**
- LangGraph graph, SQL safety check, read-only connection, budgets, adjudicator, abstention, approval pause (edits and rejections saved as new cases).
- Dockerfile and docker-compose.
- The "what changed" and reconcile steps, cause-type classification, owner lookup, routing block in the report.
- Tracing. B0 baseline. Dashboard views and their bug cases. Case set up to about 36.
- Done when: first full eval run with confidence intervals.

**Week 3: retrieval, traps, error analysis**
- Write the document corpus (definitions v1/v2, table notes, event calendar, 8–10 incident write-ups). Hybrid retrieval and its eval.
- Add injection, stale-doc, red-herring, missing-change-log and real-event cases.
- Error analysis: tag every failure, fix the top two causes, re-run with a paired comparison. Add the CI gate.
- Done when: `FAILURES.md` has before/after numbers.

**Week 3, re-planned (2026-11-30, D-059):** after the share test (D-057) and the step budget (D-058): grow the dev set to about 100 cases; strengthen B1+ with a change-log keyword rule; add business-change cases with and without a written trace, and red-herring traces; build the claim test with a lower, calibrated bar for claims that cite a written source; then the rest of the list above (retrieval eval, traps, real events, B2, CI gate) and a head-to-head against an Adtributor-style ranker and B0. Every bet has a pass rule and a stop rule written before it is built.

**Week 4: proof on new ground**
- Freeze the agent. Run the Olist held-out set once.
- Second dataset: load UCI Online Retail, write its config files, plant about 10 cases, run the transfer set once, write up the gap and any forced changes.
- MCP server: three tools over the existing graph, one smoke test that runs a case through it.
- Line up three to five analysts for the review.
- Done when: `EVAL_REPORT.md` has the Olist, held-out and transfer tables.

**Week 5 (short): polish**
- Analyst review: send 10 reports each, collect answers, write up the table.
- Judge agreement check. Optional larger-model comparison.
- Live website on Vercel in direction D (section 11), mock Slack delivery, demo video.
- `SCALING.md`, README with results at the top.
- Stretch: multi-dimension search.

Moving the MCP server and second dataset into the core plan adds about 3–4 days, which is why the plan is now five weeks, not four.

**Budget:** target $10–25 of OpenAI spend (estimate; check current prices). A hard spending limit in the OpenAI dashboard, a token cap per run, cached SQL replay in CI. Everything else is free or local.

## 13. Engineering toolkit for Claude Code

Use one methodology, one evals guide, and one docs source. More than that overlaps and wastes context.

| Tool | Role here | Install |
|---|---|---|
| **obra/superpowers** | The backbone: brainstorm → written plan → test-first build → review. | `/plugin install superpowers@claude-plugins-official` |
| **ai-evals-course/evals-skills** (Hamel Husain and Shreya Shankar) | Evals are the centerpiece, and this encodes their method: error analysis first, code checks for objective failures, judge validation against human labels, RAG evaluation, an audit of the finished pipeline. | `npx skills add https://github.com/ai-evals-course/evals-skills` |
| **Context7** (upstash/context7) | Pulls current docs for LangGraph, DuckDB, sqlglot and Langfuse so the code matches today's APIs. | `npx ctx7 setup --claude` |
| **Karpathy guidelines** | Four working rules (think first, keep it simple, small changes, verify each step). Kept as lines in `CLAUDE.md`. | No install needed |
| **Built-in `/code-review`** | A second opinion before each merge. | Built in |
| *Optional:* **mattpocock/skills**, `grill-me` only | Interviews me on the design until every branch is answered. Good rehearsal for "why did you do this?" Overlaps with superpowers elsewhere, so use only this skill. | `claude plugin install mattpocock-skills@claude-plugins-official` |

**Skip:** chief-of-staff skills (they are executive-advice or personal-assistant tools, not engineering), Spec Kit, compound-engineering, gstack and GSD (each is a second methodology on top of superpowers), and large multi-hundred-skill packs.

Note: the older `hamelsmu/evals-skills` repo is deprecated; the skills moved to `ai-evals-course/evals-skills`.

## 14. Repo layout

```
sherlog/
  README.md            results first, then demo, then how it works
  CLAUDE.md            working rules for the coding agent
  docs/
    PRIOR_ART.md       the review in section 2
    DECISIONS.md       one entry per decision, written before the code
    FAILURES.md        what broke, how found, fix, before/after
    EVAL_REPORT.md     baselines, intervals, cost, held-out results
    SCALING.md         what breaks first at 10x load
    BUILD_LOG.md       dated notes
  semantic/metrics.yaml          (one per dataset: olist, online_retail)
  context/             owners.yaml, change log, pipeline run log
  dashboards/          dashboard queries as versioned SQL views
  corpus/              definitions, table notes, calendar, incidents
  agent/               changes, validate, reconcile, attribute, graph, guard,
                       adjudicate, classify, route, retrieve
  evals/               cases/*.yaml, cases/from_review/, inject.py, scorers, baselines
  mcp_server/          MCP tools over the same graph
  web/                 the live website (Next.js on Vercel), replays saved runs
  Dockerfile, docker-compose.yml
```

## 15. Name

**Sherlog** (Sherlock + log), chosen Nov 29, 2026.
- Why it fits: the site's centrepiece is the investigation log, and the agent works like a detective. Sherlock Holmes is in the public domain.
- Taglines to try: "It was the pipeline, in the warehouse, with a bad type cast." (verdict-line format) and "That's what the data said."
- Rejected along the way: Whydunit and WhyChain (taken by similar projects), Deltective, Redstring, Alibi, Culprit, Better Call SQL, CSI: KPI.
- Not checked: other projects or packages already called Sherlog.

## 16. Open items and honest limits

- Real-event causes rest on timing and geography; say "consistent with."
- About 44 cases means wide intervals.
- Pipeline logs, the change log, owners and dashboards are simulated; Power BI / DAX itself is not covered.
- The analyst review is a small, friendly sample. It shows usefulness, not statistical proof.
- API prices were not verified; the budget is an estimate. The transfer set adds a small amount (about 10 cases, run once).
- Whether the December holiday season is clearly visible in UCI Online Retail has not been checked.
- WhyChain's and whydunit's results are self-reported in their READMEs.
- The lablab "Why Agent" hackathon entry could not be confirmed by the research.

## Sources

- WhyChain: https://github.com/Dakshhhhh-ops/whychain
- whydunit: https://github.com/Sumit99589/whydunit
- Cloud RCA failure study: https://arxiv.org/abs/2602.09937
- Amplitude evaluation: https://amplitude.com/blog/ai-analytics-agents-task-based-evaluation
- Olist dataset: https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce
- superpowers: https://github.com/obra/superpowers
- evals-skills: https://github.com/ai-evals-course/evals-skills
- Context7: https://github.com/upstash/context7
- mattpocock/skills: https://github.com/mattpocock/skills
- Full research report: earlier in the Career project conversation (Nov 29, 2026)
