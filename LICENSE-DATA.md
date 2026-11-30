# Data licenses

This repository's code is separate from the data it uses. Raw data files are
not committed. Download the Olist files from Kaggle yourself and unzip them into
`data/raw/olist/`; then `python -m agent.cli load --dataset olist` checks that
every file is present and loads them into DuckDB.

- **Olist Brazilian E-Commerce Public Dataset** — by Olist, via Kaggle.
  License: CC BY-NC-SA 4.0 (attribution, non-commercial, share-alike).
  Files derived from it in this repo (planted cases, fixtures) are shared under
  the same license.
- **UCI Online Retail** — UCI Machine Learning Repository, donated by Daqing Chen.
  License: CC BY 4.0.

The change log, pipeline run log, owners file and dashboard views in `context/`
and `dashboards/` are simulated for this project. They are not Olist's.
