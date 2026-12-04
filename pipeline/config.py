"""Paths, URLs and constants shared by the pipeline."""
from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
RAW = DATA / "raw"            # gitignored: large upstream downloads
REF = DATA / "ref"            # small reference tables (committed)
SNAPSHOTS = DATA / "snapshots"  # weekly district snapshots (committed)
SALA = DATA / "sala"          # raw xlsx/json scraped from the CDC Shiny app (committed, small)
SITE_DATA = ROOT / "site" / "public" / "data"

# Honest, generic client identification (no personal data). Note: the
# datosabiertos firewall answers HTTP 418 to user agents that contain a URL.
USER_AGENT = os.environ.get("DENGUE_MONITOR_UA", "dengue-monitor/0.1 (open-data research)")

# Plataforma Nacional de Datos Abiertos (CKAN)
CKAN_PACKAGE_URL = (
    "https://www.datosabiertos.gob.pe/api/3/action/package_show"
    "?id=2c3b2955-6252-4b9d-abd3-caeb61ccda39"
)

# CDC-MINSA "Sala situacional de enfermedades metaxénicas" (R Shiny)
SALA_URL = "https://app7.dge.gob.pe/maps2/shiny_metaxenicas_web/"

# Geographic scope: Lima department (15) and Callao (07), INEI ubigeo prefixes.
DEPARTMENTS = {"15": "LIMA", "07": "CALLAO"}
LIMA_METRO_PROVINCE = "1501"
CALLAO_PROVINCE = "0701"


def zone_for(ubigeo: str) -> str:
    """Dashboard zone for a 6-digit INEI ubigeo."""
    if ubigeo.startswith(LIMA_METRO_PROVINCE):
        return "Lima Metropolitana"
    if ubigeo.startswith(CALLAO_PROVINCE):
        return "Callao"
    if ubigeo.startswith("15"):
        return "Lima Provincias"
    raise ValueError(f"ubigeo out of scope: {ubigeo}")


# Weeks of onset still accumulating late notifications; shown as provisional.
PROVISIONAL_WEEKS = 3

# Endemic channel: number of prior years to use and years excluded as epidemic.
ENDEMIC_YEARS = 7

# Years left out of the endemic-channel reference because they were epidemic
# years in Lima (record outbreaks). Standard MINSA practice excludes epidemic years.
EPIDEMIC_YEARS = {2023, 2024}
