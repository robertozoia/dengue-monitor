"""Combine sources into the dashboard's static JSON files.

Inputs
  data/cases_hist.parquet   weekly district cases from the open-data CSV (closed years)
  data/sala/<cutoff>/       current-year district tables scraped from the CDC Sala
  data/ref/districts.csv    178 districts (Lima department + Callao)
Outputs
  data/cases_weekly.parquet      unified long table (daily-ready schema)
  data/snapshots/<cutoff>.csv    current-year weekly snapshot, used for the refresh log
  site/public/data/*.json        meta, districts, weekly, endemic, refresh_log

Usage: python -m pipeline.build
"""
from __future__ import annotations

import csv
import json
from collections import defaultdict
from datetime import datetime, timezone

import duckdb

from . import sala as sala_mod
from .config import DATA, ENDEMIC_YEARS, EPIDEMIC_YEARS, PROVISIONAL_WEEKS, SITE_DATA, SNAPSHOTS
from .endemic import channel, reference_years, zone
from .epiweek import week_end, week_start, weeks_in_year

HIST = DATA / "cases_hist.parquet"
WEEKLY_OUT = DATA / "cases_weekly.parquet"
ZONES = ("Lima Metropolitana", "Lima Provincias", "Callao")
ALL = "TOTAL"


def write_json(name: str, obj) -> None:
    SITE_DATA.mkdir(parents=True, exist_ok=True)
    path = SITE_DATA / name
    path.write_text(json.dumps(obj, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"  {name}: {path.stat().st_size / 1024:.0f} KB")


def write_snapshot(cutoff: str, rows: list[tuple]) -> None:
    SNAPSHOTS.mkdir(parents=True, exist_ok=True)
    with open(SNAPSHOTS / f"{cutoff}.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["ubigeo", "ano", "semana", "tipo_dx", "n"])
        w.writerows(sorted(rows))


def read_snapshot(path) -> dict[tuple, int]:
    with open(path, encoding="utf-8") as f:
        return {(r["ubigeo"], int(r["ano"]), int(r["semana"]), r["tipo_dx"]): int(r["n"])
                for r in csv.DictReader(f)}


def refresh_log(current_year: int) -> list[dict]:
    """Cases added between consecutive snapshots, per district and by week of onset."""
    snaps = sorted(SNAPSHOTS.glob("*.csv"))
    log = []
    for prev, cur in zip(snaps, snaps[1:]):
        a, b = read_snapshot(prev), read_snapshot(cur)
        by_district: dict[str, int] = defaultdict(int)
        by_week: dict[int, int] = defaultdict(int)
        for key in set(a) | set(b):
            if key[1] != current_year:
                continue
            d = b.get(key, 0) - a.get(key, 0)
            if d:
                by_district[key[0]] += d
                by_week[key[2]] += d
        log.append({
            "date": cur.stem, "previous": prev.stem,
            "added": sum(by_district.values()),
            "by_district": dict(sorted(by_district.items(), key=lambda kv: -kv[1])),
            "by_week": dict(sorted(by_week.items())),
        })
    return log


def main() -> None:
    districts = sala_mod.load_districts()
    meta_d = {d["ubigeo"]: d for d in districts}
    con = duckdb.connect()

    # --- historical weeks from the open-data CSV ---------------------------------
    hist = con.sql(f"""select ubigeo, ano, semana, tipo_dx, sum(n)::int n from '{HIST}'
                       group by all""").fetchall()
    csv_max_year = max(r[1] for r in hist)
    unknown = sorted({r[0] for r in hist} - set(meta_d))
    if unknown:
        raise RuntimeError(f"CSV ubigeos missing from reference table: {unknown}")

    # --- current year from the Sala ----------------------------------------------
    cutoff_dir = sala_mod.latest_cutoff()
    if cutoff_dir is None:
        raise RuntimeError("No scraped Sala cutoff in data/sala/; run pipeline.scrape_sala first")
    sala = sala_mod.load(cutoff_dir)
    if sala.unmatched:
        raise RuntimeError(f"Sala district names not matched to ubigeo: {sala.unmatched}")
    m = sala.manifest
    cur_year, cur_week = m["year"], m["week"]
    sala_rows = [r for r in sala.weekly if r[1] > csv_max_year]
    write_snapshot(m["cutoff"], [r for r in sala.weekly if r[1] == cur_year])

    # Cross-check the overlapping closed year between both sources.
    check = {}
    for y in range(max(2021, csv_max_year - 1), csv_max_year + 1):
        csv_tot = sum(r[4] for r in hist if r[1] == y)
        sala_tot = sum(v.get(y, 0) for v in sala.yearly.values())
        check[y] = {"csv": csv_tot, "sala": sala_tot}
        print(f"check {y}: csv={csv_tot:,} sala={sala_tot:,}")

    # --- unified long table (daily-ready schema) ---------------------------------
    rows = [(*r, "datosabiertos") for r in hist] + [(*r, "sala") for r in sala_rows]
    con.execute("""create table weekly(ubigeo varchar, date_start date, date_end date,
                   granularity varchar, ano int, semana int, tipo_dx varchar, n int, source varchar)""")
    con.executemany("insert into weekly values (?,?,?,?,?,?,?,?,?)", [
        (ub, week_start(y, w), week_end(y, w), "week", y, w, dx, n, src)
        for ub, y, w, dx, n, src in rows if w <= weeks_in_year(y)
    ])
    con.execute(f"""copy (select *, '{m['cutoff']}'::date snapshot_date from weekly
                    order by ubigeo, ano, semana, tipo_dx)
                    to '{WEEKLY_OUT}' (format parquet, compression zstd)""")

    # --- weekly series per district / zone / total -------------------------------
    series: dict[str, dict[int, list[int]]] = defaultdict(dict)
    confirmed_cur: dict[str, list[int]] = {}

    def add(key: str, year: int, week: int, n: int) -> None:
        arr = series[key].setdefault(year, [0] * weeks_in_year(year))
        arr[week - 1] += n

    for ub, y, w, dx, n, _src in rows:
        if w > weeks_in_year(y):
            continue  # guards against malformed week numbers
        for key in (ub, meta_d[ub]["zone"], ALL):
            add(key, y, w, n)
            if y == cur_year and dx == "C":
                confirmed_cur.setdefault(key, [0] * weeks_in_year(y))[w - 1] += n
    for key in series:  # current year: weeks after the cutoff are unknown, not zero
        if cur_year in series[key]:
            series[key][cur_year] = series[key][cur_year][:cur_week]
    for key in confirmed_cur:
        confirmed_cur[key] = confirmed_cur[key][:cur_week]

    # --- endemic channel ----------------------------------------------------------
    available = set(range(min(r[1] for r in hist), cur_year))
    ref_years = reference_years(cur_year, ENDEMIC_YEARS, EPIDEMIC_YEARS, available)
    keys = [d["ubigeo"] for d in districts] + list(ZONES) + [ALL]
    endemic = {k: channel(series.get(k, {}), cur_year, ref_years) for k in keys}

    # --- district & zone indicators ----------------------------------------------
    last_complete = cur_week  # most recent week in the data (provisional, but best available)

    def window(key: str, end_week: int, n: int = 4) -> int:
        cur = series.get(key, {}).get(cur_year, [])
        return sum(cur[max(0, end_week - n):end_week])

    def indicators(key: str, pop: int) -> dict:
        cur = series.get(key, {}).get(cur_year, [])
        ch = endemic[key]
        wk = last_complete - 1
        last = cur[wk] if wk < len(cur) else 0
        last4, prev4 = window(key, last_complete), window(key, last_complete - 4)
        prev_year = series.get(key, {}).get(cur_year - 1, [])
        return {
            "casos": sum(cur),
            "casos_prev_year_same_period": sum(prev_year[:cur_week]),
            "last_week": last,
            "last4": last4,
            "prev4": prev4,
            "growth": round((last4 - prev4) / prev4, 3) if prev4 else None,
            "incidencia": round(sum(cur) / pop * 1e5, 2) if pop else None,
            "incidencia_last4": round(last4 / pop * 1e5, 2) if pop else None,
            "alert": zone(last, ch["q1"][wk], ch["q2"][wk], ch["q3"][wk]),
        }

    out_districts = []
    zone_tot: dict[str, dict] = defaultdict(lambda: defaultdict(int))
    for d in districts:
        ub = d["ubigeo"]
        c = sala.current.get(ub, {})
        pop = c.get("poblacion", 0)
        rec = {
            "ubigeo": ub, "distrito": d["distrito"], "provincia": d["provincia"], "zone": d["zone"],
            "lat": float(d["lat"]), "lon": float(d["lon"]), "poblacion": pop,
            **indicators(ub, pop),
            **{k: c.get(k, 0) for k in ("confirmados", "probables", "grave", "con_signos",
                                         "sin_signos", "defunciones", "defunciones_dengue",
                                         "defunciones_investigacion")},
            "casos_sala": c.get("casos", 0),
        }
        out_districts.append(rec)
        for agg in (d["zone"], ALL):
            for k in ("poblacion", "confirmados", "probables", "grave", "con_signos", "sin_signos",
                      "defunciones", "defunciones_dengue", "defunciones_investigacion", "casos_sala"):
                zone_tot[agg][k] += rec[k]
    out_zones = [{"key": k, **dict(zone_tot[k]), **indicators(k, zone_tot[k]["poblacion"])}
                 for k in (*ZONES, ALL)]

    mismatch = [(r["ubigeo"], r["casos"], r["casos_sala"]) for r in out_districts
                if r["casos"] != r["casos_sala"]]
    if mismatch:
        print(f"warning: weekly sum != Sala total for {len(mismatch)} districts, e.g. {mismatch[:5]}")

    meta_path = DATA / "ref" / "dengue_csv.meta.json"
    csv_meta = json.loads(meta_path.read_text()) if meta_path.exists() else {}
    log = refresh_log(cur_year)
    meta = {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "cutoff": m["cutoff"], "year": cur_year, "week": cur_week,
        "week_start": week_start(cur_year, cur_week).isoformat(),
        "sala_updated": m.get("updated"), "sala_scraped_at": m.get("scraped_at"),
        "csv_last_modified": csv_meta.get("last_modified"), "csv_max_year": csv_max_year,
        "provisional_weeks": PROVISIONAL_WEEKS,
        "endemic_reference_years": ref_years, "epidemic_years_excluded": sorted(EPIDEMIC_YEARS),
        "first_year": min(available), "cross_check": check,
        "n_districts": len(out_districts),
        "snapshots": [p.stem for p in sorted(SNAPSHOTS.glob("*.csv"))],
    }

    print("writing site data:")
    write_json("meta.json", meta)
    write_json("districts.json", {"districts": out_districts, "zones": out_zones})
    write_json("weekly.json", {
        "year": cur_year,
        "series": {k: {str(y): v for y, v in sorted(ys.items())} for k, ys in series.items()},
        "confirmed": confirmed_cur,
    })
    write_json("endemic.json", {"year": cur_year, "reference_years": ref_years, "channels": endemic})
    write_json("refresh_log.json", log)
    tot = next(z for z in out_zones if z["key"] == ALL)
    print(f"done: {cur_year} SE{cur_week} cutoff {m['cutoff']}: {tot['casos']:,} cases, "
          f"{tot['defunciones']} deaths in {len(out_districts)} districts")


if __name__ == "__main__":
    main()
