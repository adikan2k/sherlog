# Sherlog's website

A static Next.js site (decision D-078 in `docs/DECISIONS.md`), live at
<https://sherlog-xi.vercel.app/>. It replays four saved investigations (D-081), each the first
of its three runs, plays back the live airline replay one day at a time (`/airline`, D-084),
and shows the scoreboard, the failure log and how Sherlog works. It never calls a model or
runs a query.

## Run it

```powershell
npm --prefix site install
```

```powershell
npm --prefix site run dev
```

`npm --prefix site run build` writes the finished site to `site/out/` (one folder per page).
To check the built site, serve that folder, for example with Python:

```powershell
python -m http.server 4000 --directory site/out
```

Add `?reduced` to any address to see every page in its final state with animation off.

## Where the numbers come from

Every number is read from `site/data/*.json`. Those files are written by one script, from
saved run files, the result reports, `docs/FAILURES.md` and `LICENSE-DATA.md`, and are
committed. A test fails if a page shows a digit that does not come from them
(`tests/test_site_text.py`). To refresh the data after a new run or report (needs the Olist
database loaded):

```powershell
uv run python -m scripts.export_site_data
```

The airline page has its own file, `site/data/airline.json`, written from the saved replay
run (needs that run in the data folder):

```powershell
uv run python -m scripts.export_airline_data --run r002 --statistics-run r001
```

## Deploy on Vercel

The live site is the owner's Vercel project. To set up a new one, import the repository in Vercel, then set:
- Root directory: `site`
- Framework preset: Next.js
- Build command: `npm run build` (the default)
- Output directory: `out`

No environment variables are needed.
