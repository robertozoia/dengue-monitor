"""Normalise one scraped Sala cutoff (data/sala/<cutoff>/) into tidy tables keyed by ubigeo."""
from __future__ import annotations

import csv
import json
from dataclasses import dataclass, field
from pathlib import Path

import openpyxl

from .config import REF, SALA
from .names import norm


def load_districts() -> list[dict]:
    with open(REF / "districts.csv", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _rows(path: Path) -> list[dict]:
    ws = openpyxl.load_workbook(path, read_only=True).active
    rows = list(ws.iter_rows(values_only=True))
    head = [str(h) for h in rows[0]]
    return [dict(zip(head, r)) for r in rows[1:] if r[0] and str(r[0]).strip() != "Total"]


def latest_cutoff() -> Path | None:
    dirs = sorted(d for d in SALA.iterdir() if (d / "manifest.json").exists()) if SALA.exists() else []
    return dirs[-1] if dirs else None


@dataclass
class SalaCutoff:
    manifest: dict
    current: dict[str, dict] = field(default_factory=dict)   # ubigeo -> current-year indicators
    weekly: list[tuple] = field(default_factory=list)        # (ubigeo, ano, semana, tipo_dx, n)
    yearly: dict[str, dict] = field(default_factory=dict)    # ubigeo -> {year: total}
    unmatched: list[str] = field(default_factory=list)


def load(cutoff_dir: Path) -> SalaCutoff:
    manifest = json.loads((cutoff_dir / "manifest.json").read_text(encoding="utf-8"))
    by_key = {d["key"]: d["ubigeo"] for d in load_districts()}
    out = SalaCutoff(manifest=manifest)

    def ubigeo(prov: str, dist: str) -> str | None:
        ub = by_key.get(f"{norm(prov)}|{norm(dist)}")
        if ub is None:
            out.unmatched.append(f"{prov}|{dist}")
        return ub

    for p in manifest["provinces"]:
        prov = p["provincia"]
        stem = f"{p['departamento']}_{prov}".replace(" ", "-")
        for r in _rows(cutoff_dir / f"{stem}__tbl06b.xlsx"):
            ub = ubigeo(prov, r["geo"])
            if not ub:
                continue
            out.current.setdefault(ub, {}).update(
                casos=int(r["casos"] or 0),
                poblacion=int(r["poblacion"] or 0),
                incidencia=float(r["incidencia_100mil_hab"] or 0),
                defunciones=int(r["defunciones"] or 0),
                defunciones_dengue=int(r["defunciones_dengue"] or 0),
                defunciones_investigacion=int(r["defunciones_investigacion"] or 0),
            )
        for r in _rows(cutoff_dir / f"{stem}__tbl06c.xlsx"):
            ub = ubigeo(prov, r["geo"])
            if not ub:
                continue
            out.current.setdefault(ub, {}).update(
                confirmados=int(r["casos_CONFIRMADO"] or 0),
                probables=int(r["casos_PROBABLE"] or 0),
                grave=int(r["casos_DENGUE GRAVE"] or 0),
                con_signos=int(r["casos_DENGUE CON SIGNOS DE ALARMA"] or 0),
                sin_signos=int(r["casos_DENGUE SIN SIGNOS DE ALARMA"] or 0),
            )
        for r in _rows(cutoff_dir / f"{stem}__tbl06a.xlsx"):
            ub = ubigeo(prov, r["geo"])
            if not ub:
                continue
            out.yearly[ub] = {int(k.split("_")[1]): int(v or 0) for k, v in r.items() if k.startswith("total_")}
        weekly = json.loads((cutoff_dir / f"{stem}__weekly.json").read_text(encoding="utf-8"))
        for dist, series in weekly.items():
            ub = ubigeo(prov, dist)
            if not ub:
                continue
            for label, vals in series.items():
                year, week = (int(x) for x in label.split("-"))
                for name, code in (("CONFIRMADO", "C"), ("PROBABLE", "P")):
                    n = int(vals.get(name, 0) or 0)
                    if n:
                        out.weekly.append((ub, year, week, code, n))
    out.unmatched = sorted(set(out.unmatched))
    return out
