# Simulated company context for Olist

Everything in this folder is **simulated**. Olist's public data has no change
log, no pipeline log and no record of who owns what, so this project makes them
up to test routing and the data checks (decision D-017 in `docs/DECISIONS.md`).

- `owners.yaml` is hand-written: an invented team for every metric, table,
  pipeline and business area.
- `changelog.jsonl` holds 80 harmless background entries, generated from a fixed
  seed by `python -m evals.cli changelog --dataset olist --seed 20261130`.
  Planted cases add their own entries on top when they are built.
- The pipeline run log is not stored here. It is generated from whichever
  database is being investigated, so it always agrees with that database.
