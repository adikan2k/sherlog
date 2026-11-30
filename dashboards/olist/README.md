# Simulated dashboard queries for Olist

Everything in this folder is **simulated**. Olist has no BI tool. Each file is the
saved query behind an imagined weekly dashboard (`<metric>_weekly`), written straight
from the raw tables. On the untouched data every one returns exactly the official
metric (`tests/test_reconcile.py` checks it), so a dashboard-bug case is the only way
the two can disagree (decision D-029). `{start}` and `{end}` are filled in by code.
