# DECISIONS.md

One entry per decision, written before the code. Format: Decision, Why,
Alternatives, Revisit if. Entries D-001 to D-010 come from the planning phase
(Nov 29, 2026); challenge any of them during brainstorming.

## D-001 Real base data: Olist
- **Decision:** Olist Brazilian E-Commerce (about 99,000 orders, 2017–2018) is the base dataset.
- **Why:** real mess (seasonality, gaps, a fading tail) and real events with publicly known causes (Black Friday 2017, the May 2018 truckers' strike).
- **Alternatives:** fully synthetic data (what one prior project did; proves less).
- **Revisit if:** the real events turn out not to be reproducible in week 1.

## D-002 Numbers come from code; an adjudicator re-runs every query
- **Decision:** the model never produces a figure. Code computes, and a final step re-executes each cited query and compares.
- **Why:** a 2026 study of root-cause agents found misread results in about 71% of runs across models, and concluded prompt changes alone don't fix it.
- **Alternatives:** trust the model's reading of query results (the single-prompt baseline we compare against).
- **Revisit if:** never, for anything that reaches a report.

## D-003 LangGraph for orchestration
- **Decision:** the investigation is a LangGraph state graph.
- **Why:** explicit state, bounded loops, a pause for human approval, checkpoints for replay and resume.
- **Alternatives:** a plain Python loop (about 300 lines; would work, but pause/resume and replay would be hand-built).
- **Revisit if:** the graph adds more friction than the checkpointing saves.

## D-004 DuckDB, opened read-only
- **Decision:** DuckDB file per case, read-only connection.
- **Why:** no server; read-only is enforced by the connection, not by a prompt; one database file per planted case is trivial.
- **Alternatives:** Postgres (more ops, no added story).
- **Revisit if:** concurrency needs outgrow a file database.

## D-005 YAML for metric definitions and ownership
- **Decision:** `semantic/metrics.yaml` (versioned definitions) and `context/owners.yaml`.
- **Why:** versioned definitions make the "definition changed" cases possible; routing becomes a testable lookup.
- **Alternatives:** dbt MetricFlow, a data catalog (the production path; too heavy for five weeks).
- **Revisit if:** a second dataset's config becomes painful to write by hand.

## D-006 Retrieval: SQLite FTS5 + small embeddings, fused; no vector database
- **Decision:** keyword search and embedding search combined by rank fusion, with validity-date filters.
- **Why:** the corpus is small (about 60–150 docs); exact metric and column names matter, which keyword search handles best.
- **Alternatives:** Qdrant or pgvector (unneeded at this size).
- **Revisit if:** recall@5 on the labeled queries is poor.

## D-007 Small model by default
- **Decision:** a small OpenAI model for all agent calls; a larger one only in one final comparison run.
- **Why:** budget; and it yields a measured answer to "is the bigger model worth it?"
- **Revisit if:** false-cause rate with the small model is above target.

## D-008 Public demo replays saved runs
- **Decision:** the Vercel site replays recorded investigations; fresh runs happen locally.
- **Why:** it cannot go down, costs nothing per visitor, exposes no key. A comparable project's live demo was reported down for a month.
- **Alternatives:** a capped "run it live" button with a hosted backend (optional later).

## D-009 Custom pytest eval harness
- **Decision:** write the scorers ourselves.
- **Why:** scoring is structured (right segment, right cause type, right owner, numbers re-run), which generic RAG eval libraries don't cover.
- **Alternatives:** DeepEval, promptfoo, Ragas (possible later for the report-readability judge only).

## D-010 Second dataset is config-only
- **Decision:** UCI Online Retail is run with new config files and zero agent code changes, once, after Olist work is frozen.
- **Why:** it is the honest test of "does it work on data it wasn't built on?"
- **Revisit if:** never; forced code changes get logged as failures instead.
