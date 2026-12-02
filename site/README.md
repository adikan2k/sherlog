# Sherlog's website

A static Next.js site (decision D-078 in `docs/DECISIONS.md`). Every number it shows is
read from `site/data/*.json`, which `scripts/export_site_data.py` writes from saved run
files; no figure is typed into a page.

```powershell
npm --prefix site install
```

```powershell
npm --prefix site run dev
```

`npm --prefix site run build` writes the finished site to `site/out/`. Deployment is on
Vercel, with `site` as the project's root directory.
