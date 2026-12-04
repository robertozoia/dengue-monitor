"""One-off: build district reference table and simplified boundaries.

Input: HDX COD-AB Peru `per_admin3.geojson` (CC BY-IGO), from
https://data.humdata.org/dataset/cod-ab-per (per_admin_boundaries.geojson.zip).

Outputs:
  data/ref/districts.csv                 178 districts with INEI ubigeo, names, zone, centroid
  site/public/data/districts.topo.json   simplified TopoJSON (needs `npx mapshaper`)

Usage: python -m pipeline.geo path/to/per_admin3.geojson
"""
from __future__ import annotations

import csv
import json
import subprocess
import sys
from pathlib import Path

from .config import DATA, DEPARTMENTS, REF, SITE_DATA, zone_for
from .names import norm

CACHE = DATA / "cache"
EXPECTED = 178  # Lima department (171) + Callao (7)


def main(admin3: Path) -> None:
    gj = json.loads(admin3.read_text(encoding="utf-8"))
    feats = []
    rows = []
    for f in gj["features"]:
        p = f["properties"]
        pcode = p["adm3_pcode"]
        ubigeo = pcode.removeprefix("PE")
        if ubigeo[:2] not in DEPARTMENTS:
            continue
        rows.append({
            "ubigeo": ubigeo,
            "distrito": p["adm3_name"],
            "provincia": p["adm2_name"],
            "departamento": p["adm1_name"],
            "zone": zone_for(ubigeo),
            "key": f"{norm(p['adm2_name'])}|{norm(p['adm3_name'])}",
            "area_km2": round(p["area_sqkm"], 2),
            "lat": round(p["center_lat"], 5),
            "lon": round(p["center_lon"], 5),
        })
        feats.append({"type": "Feature", "properties": {"ubigeo": ubigeo}, "geometry": f["geometry"]})
    if len(rows) != EXPECTED:
        raise RuntimeError(f"expected {EXPECTED} districts, got {len(rows)}")
    rows.sort(key=lambda r: r["ubigeo"])

    REF.mkdir(parents=True, exist_ok=True)
    with open(REF / "districts.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print(f"wrote {REF / 'districts.csv'} ({len(rows)} districts)")

    CACHE.mkdir(parents=True, exist_ok=True)
    raw = CACHE / "districts.geojson"
    raw.write_text(json.dumps({"type": "FeatureCollection", "features": feats}))
    SITE_DATA.mkdir(parents=True, exist_ok=True)
    out = SITE_DATA / "districts.topo.json"
    # Visvalingam simplification keeping shared borders; 6 % of vertices keeps
    # small Lima Metro districts recognisable while staying well under 1 MB.
    subprocess.run(
        ["npx", "--yes", "mapshaper", str(raw), "-simplify", "6%", "keep-shapes",
         "-clean", "-rename-layers", "districts",
         "-o", str(out), "format=topojson", "quantization=1e5"],
        check=True,
    )
    print(f"wrote {out} ({out.stat().st_size / 1024:.0f} KB)")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
