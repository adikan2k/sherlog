# Simulated company context for UCI Online Retail

Almost everything in this folder is **simulated**. The retailer's public data has no
change log, no pipeline log and no record of who owns what, so this project makes them up
to test routing and the data checks (decisions D-017 and D-076 in `docs/DECISIONS.md`).
None of it is the retailer's.

- `owners.yaml` is hand-written: an invented team for every metric, the table, the
  pipeline, each business area and the dashboards.
- `changelog.jsonl` holds 140 harmless background entries (80 technical, 60 business),
  generated from a fixed seed by
  `python -m evals.cli changelog --dataset online_retail --seed 20261202`.
  Planted cases add their own entries on top when they are built.
- The pipeline run log is not stored here. It is generated from whichever database is
  being investigated, so it always agrees with that database.
- `events.yaml` is the one **real** file: public UK holidays of 2011, each with its source.
