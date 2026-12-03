# Data licenses

This repository's code is separate from the data it uses. Raw data files are
not committed. Download the Olist files from Kaggle yourself and unzip them into
`data/raw/olist/`; then `python -m agent.cli load --dataset olist` checks that
every file is present and loads them into DuckDB.

- **Olist Brazilian E-Commerce Public Dataset** — by Olist, via Kaggle.
  License: CC BY-NC-SA 4.0 (attribution, non-commercial, share-alike).
  Files derived from it in this repo (planted cases, fixtures) are shared under
  the same license.
- **UCI Online Retail** — UCI Machine Learning Repository, dataset 352, donated by
  Daqing Chen. License: CC BY 4.0.
  Download `online+retail.zip` from
  <https://archive.ics.uci.edu/dataset/352/online+retail> and unzip
  `Online Retail.xlsx` into `data/raw/online_retail/`. Then:

  ```
  python scripts/online_retail_to_csv.py
  python -m agent.cli load --dataset online_retail
  ```

  The first command writes `online_retail.csv` beside the Excel file. It changes no
  value and drops no row; it adds one column, `line_id` (the row's position in the
  file), because the raw file has no unique key. It needs DuckDB's `excel`
  extension, which DuckDB downloads once.

- **US airline on-time data** — U.S. Department of Transportation, Bureau of
  Transportation Statistics (BTS), "Reporting Carrier On-Time Performance (1987-present)",
  <https://www.transtats.bts.gov/Tables.asp?QO_VQ=EFD>. A work of the US federal
  government; such works are generally not subject to copyright in the United States
  (17 U.S.C. § 105). The BTS table page and DOT's web policies state no licence or
  restriction for it; that was checked on 2026-12-02, and no explicit BTS reuse statement
  was found. Credit the source as above. Used for the replay brief's Step 0 check
  (`scripts/airline_event_check.py`) and the live airline replay (`scripts/airline_download.py`
  writes the monthly archive under the data folder); no raw or archive file is committed.

The change log, pipeline run log, owners file and dashboard views in `context/`
and `dashboards/` are simulated for this project. They are not Olist's, and they
are not the UK retailer's.
