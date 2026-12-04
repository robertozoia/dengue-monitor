# Dengue monitor: Lima Metropolitana, Lima Provincias and Callao

A static dashboard of dengue cases for the 178 districts of the Lima department (Lima Metropolitana plus the nine Lima Provincias) and Callao. A scheduled Python pipeline feeds it.

## Data sources and what they actually give

| Years | Source | Granularity |
|---|---|---|
| 2000 → last closed year | [CDC-MINSA open data, "Vigilancia epidemiológica de dengue"](https://www.datosabiertos.gob.pe/dataset/vigilancia-epidemiol%C3%B3gica-de-dengue) (ODC-BY) | One row per case, with district (ubigeo), **epi week of onset**, confirmed/probable, clinical form, age and sex |
| Current year | [CDC-MINSA Sala situacional (Shiny)](https://app7.dge.gob.pe/maps2/shiny_metaxenicas_web/) | Weekly series per district (confirmed/probable), plus per-district totals: deaths, population, incidence, clinical form |
| — | [HDX COD-AB Peru](https://data.humdata.org/dataset/cod-ab-per) (CC BY-IGO) | District boundaries, INEI ubigeo |

**There is no public daily data per district.** The finest published unit is the epidemiological week (SE) of symptom onset. Exact dates exist only in MINSA's restricted NotiWeb system.

The pipeline therefore:
- saves a snapshot every time MINSA publishes (`data/snapshots/`);
- shows the difference between snapshots as the "cases added per update" reporting series.

The data model (`data/cases_weekly.parquet`: `date_start`, `date_end`, `granularity`, …) can take daily rows if record-level access is ever granted.

Things to know about the data:
- **District = probable place of infection**, not residence.
- **Reporting lag:** the last 3 weeks always undercount, so they are shaded as provisional.
- **Malformed CSV:** the open-data CSV has broken quoting in the free-text locality column. Standard CSV readers silently merge about 32,000 lines, so `parse_cases.py` parses from the right instead.
- **Portal firewall:** the open-data portal answers **HTTP 418** to user agents that contain a URL, and sometimes drops connections. `fetch_cases.py` sends a plain UA and retries.
- **Shiny quirks:** the Shiny app occasionally drops an input change, so the scraper retries selections.

## Layout

```
pipeline/            Python 3.12+, uv
  fetch_cases.py     download open-data CSV if upstream changed (metadata in data/ref/dengue_csv.meta.json)
  parse_cases.py     robust line parser -> data/cases_hist.parquet (Lima + Callao, weekly)
  scrape_sala.py     Playwright scrape of the Sala -> data/sala/<cutoff>/ (xlsx exports + weekly JSON)
  sala.py            normalise a scraped cutoff, join names to ubigeo
  endemic.py         endemic channel (quartiles), alert zones
  epiweek.py         MINSA/MMWR epidemiological calendar
  build.py           combine -> site/public/data/*.json, snapshots, cases_weekly.parquet
  geo.py             one-off: HDX boundaries -> data/ref/districts.csv + districts.topo.json
  run.py             full update (each source fails independently)
site/                Vite + TypeScript, d3-geo map, Observable Plot charts
.github/workflows/update.yml   daily run, commit data, deploy to GitHub Pages
```

## Running locally

```sh
uv sync --group dev
uv run playwright install chromium     # once
uv run pytest
uv run python -m pipeline.run          # fetch + scrape + build (scrape takes ~15–25 min)
uv run python -m pipeline.build        # rebuild JSON from committed data only

cd site && npm install && npm run dev  # http://localhost:5173
```

Regenerating the boundaries (rarely needed) takes two steps:
1. Download `per_admin_boundaries.geojson.zip` from HDX and unzip it.
2. Run `uv run python -m pipeline.geo path/to/per_admin3.geojson`. This needs `npx mapshaper`.

## Docker

One `Dockerfile` builds two images:
- `web`: nginx serving the built dashboard.
- `pipeline`: Python, uv and headless Chromium.

`docker-compose.yml` wires them together:

```sh
docker compose up -d --build              # dashboard on http://localhost:8080, pipeline runs now and every 24 h
docker compose logs -f pipeline           # follow the scheduled runs
docker compose run --rm pipeline-once     # one update right now
docker compose run --rm pipeline-once python -m pipeline.run --force   # re-download and re-scrape
```

- **Shared data:** both services bind-mount `data/` and `site/public/data/`. The dashboard serves new data as soon as the pipeline writes it, with no rebuild, and the files stay in the repo for committing.
- **Settings:** `WEB_PORT` (default 8080) and `UPDATE_INTERVAL_HOURS` (default 24).
- **Standalone:** the images also work without the bind mounts, using the data committed at build time.
- **File ownership:** the pipeline container runs as root. On Linux hosts, the files it writes into `data/` are owned by root (`sudo chown -R $USER data site/public/data` if needed). Docker Desktop on macOS maps ownership automatically.

## Scheduling

The workflow runs daily at 08:00 Lima time:
- downloads the CSV only when its CKAN `last_modified` changes;
- scrapes the Sala only when a new cutoff appears;
- commits the data and deploys the site.

If a source fails, the site is rebuilt from the previous data and the run is flagged.

**Caveat:** the Peruvian government servers may block cloud runner IP ranges. If the scheduled job keeps failing on fetch or scrape, run `uv run python -m pipeline.run` from a machine in Peru (cron/launchd) and push the resulting `data/` changes. The workflow still builds and deploys on push.

## Endemic channel

For each week, the channel is Q1, the median and Q3 of that week's cases over the previous 7 years (`config.ENDEMIC_YEARS`). Epidemic years are excluded (`config.EPIDEMIC_YEARS`, default 2023 and 2024: record outbreaks in Lima).

A district's status is the zone its latest week falls in. In districts with almost no history the channel is near zero, so a single case reads as "epidemia". This is how the method behaves, not a bug, and it is documented in the dashboard.
