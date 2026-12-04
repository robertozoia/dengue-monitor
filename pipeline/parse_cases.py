"""Parse the MINSA dengue CSV into a compact weekly district table.

The upstream CSV has malformed quoting in the free-text `localidad` column
(e.g. `"PSJE. VICTORIA N"51"`), which makes standard CSV readers silently merge
tens of thousands of lines. We parse each line from the right instead: the
last 11 fields are well-formed codes, the first 3 are department/province/district
names, and whatever sits in between is the locality text, which we drop.

Output: data/cases_hist.parquet, one row per
(ubigeo, ano, semana, tipo_dx, severity, age_grp, sexo) with a count `n`.

Usage: python -m pipeline.parse_cases [path/to/dengue.csv]
"""
from __future__ import annotations

import sys
from collections import Counter
from pathlib import Path

import duckdb

from .config import DATA, DEPARTMENTS, RAW

OUT = DATA / "cases_hist.parquet"
NAMES_OUT = DATA / "ref" / "csv_district_names.csv"

SEVERITY = {"A97.0": "sin_signos", "A97.1": "con_signos", "A97.2": "grave"}
HEADER = (
    "departamento,provincia,distrito,localidad,enfermedad,ano,semana,diagnostic,"
    "tipo_dx,diresa,ubigeo,localcod,edad,tipo_edad,sexo"
)


def age_group(edad: str, tipo_edad: str) -> str:
    """MINSA life-course groups (curso de vida)."""
    try:
        age = int(edad)
    except ValueError:
        return "desconocido"
    if tipo_edad in ("M", "D"):  # months / days -> under 1 year
        return "nino"
    if age <= 11:
        return "nino"
    if age <= 17:
        return "adolescente"
    if age <= 29:
        return "joven"
    if age <= 59:
        return "adulto"
    return "adulto_mayor"


class ParseError(ValueError):
    pass


def parse_line(line: str) -> dict:
    right = line.rstrip("\r\n").rsplit(",", 11)
    if len(right) != 12:
        raise ParseError("too few fields")
    left = right[0].split(",", 3)
    if len(left) != 4:
        raise ParseError("too few leading fields")
    unq = lambda s: s.strip().strip('"').strip()
    (enfermedad, ano, semana, diagnostic, tipo_dx, diresa, ubigeo,
     localcod, edad, tipo_edad, sexo) = (unq(x) for x in right[1:])
    if not (len(ubigeo) == 6 and ubigeo.isdigit()):
        raise ParseError(f"bad ubigeo {ubigeo!r}")
    if tipo_dx not in ("C", "P", "S"):
        raise ParseError(f"bad tipo_dx {tipo_dx!r}")
    return {
        "departamento": unq(left[0]),
        "provincia": unq(left[1]),
        "distrito": unq(left[2]),
        "ano": int(ano),
        "semana": int(semana),
        "diagnostic": diagnostic,
        "tipo_dx": tipo_dx,
        "diresa": diresa,
        "ubigeo": ubigeo,
        "edad": edad,
        "tipo_edad": tipo_edad,
        "sexo": sexo,
    }


def parse(path: Path) -> tuple[Counter, dict, dict]:
    counts: Counter = Counter()
    names: dict[str, tuple[str, str, str, str]] = {}
    stats = {"lines": 0, "errors": 0, "in_scope": 0}
    with open(path, encoding="utf-8", errors="replace") as f:
        header = next(f).strip()
        if header != HEADER:
            raise RuntimeError(f"Unexpected CSV header (upstream schema changed?):\n{header}")
        for line in f:
            stats["lines"] += 1
            try:
                r = parse_line(line)
            except ParseError:
                stats["errors"] += 1
                continue
            if r["ubigeo"][:2] not in DEPARTMENTS:
                continue
            stats["in_scope"] += 1
            key = (
                r["ubigeo"], r["ano"], r["semana"], r["tipo_dx"],
                SEVERITY.get(r["diagnostic"], "desconocido"),
                age_group(r["edad"], r["tipo_edad"]), r["sexo"] or "?",
            )
            counts[key] += 1
            names.setdefault(r["ubigeo"], (r["departamento"], r["provincia"], r["distrito"], r["diresa"]))
    return counts, names, stats


def main(path: Path = RAW / "dengue.csv") -> None:
    counts, names, stats = parse(path)
    print(f"lines={stats['lines']:,} errors={stats['errors']} lima+callao rows={stats['in_scope']:,}")
    if stats["errors"] > stats["lines"] * 0.001:
        raise RuntimeError(f"Too many unparseable lines: {stats['errors']}")
    rows = [(*k, n) for k, n in counts.items()]
    con = duckdb.connect()
    con.execute(
        "create table t(ubigeo varchar, ano integer, semana integer, tipo_dx varchar, "
        "severity varchar, age_grp varchar, sexo varchar, n integer)"
    )
    con.executemany("insert into t values (?,?,?,?,?,?,?,?)", rows)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    con.execute(f"copy (select * from t order by all) to '{OUT}' (format parquet, compression zstd)")
    NAMES_OUT.parent.mkdir(parents=True, exist_ok=True)
    with open(NAMES_OUT, "w", encoding="utf-8") as f:
        f.write("ubigeo,departamento,provincia,distrito,diresa\n")
        for ub in sorted(names):
            f.write(",".join([ub, *(f'"{x}"' for x in names[ub])]) + "\n")
    summary = con.sql(
        "select min(ano), max(ano), count(distinct ubigeo), sum(n) from t"
    ).fetchall()[0]
    print(f"wrote {OUT.relative_to(DATA.parent)}: years {summary[0]}-{summary[1]}, "
          f"{summary[2]} districts, {summary[3]:,} cases, {len(rows):,} rows")


if __name__ == "__main__":
    main(Path(sys.argv[1]) if len(sys.argv) > 1 else RAW / "dengue.csv")
