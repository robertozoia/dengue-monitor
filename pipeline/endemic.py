"""Endemic channel (canal endémico) by quartiles, as used by Peru's CDC-MINSA.

For each epidemiological week, take the case counts of that week in the
reference years and compute Q1, median and Q3. The weekly count of the current
year then falls in one of four zones:
  exito (success)  < Q1
  seguridad        Q1 .. median
  alerta           median .. Q3
  epidemia         > Q3
"""
from __future__ import annotations

from statistics import quantiles

from .epiweek import weeks_in_year

ZONES = ("exito", "seguridad", "alerta", "epidemia")


def reference_years(target: int, n_years: int, excluded: set[int], available: set[int]) -> list[int]:
    """The `n_years` years before `target`, minus excluded (epidemic) years and years without data."""
    return [y for y in range(target - n_years, target) if y not in excluded and y in available]


def _quartiles(values: list[float]) -> tuple[float, float, float]:
    if len(values) == 1:
        v = float(values[0])
        return v, v, v
    q1, q2, q3 = quantiles(values, n=4, method="inclusive")
    return q1, q2, q3


def channel(series: dict[int, list[int]], target: int, years: list[int]) -> dict[str, list[float]]:
    """series: year -> weekly counts (index 0 = SE 1). Missing years count as all-zero."""
    n_weeks = weeks_in_year(target)
    q1s, q2s, q3s = [], [], []
    for w in range(n_weeks):
        vals = []
        for y in years:
            ys = series.get(y) or [0] * weeks_in_year(y)
            # SE 53 only exists in some years: fall back to SE 52.
            vals.append(ys[w] if w < len(ys) else ys[-1])
        if not vals:
            q1s.append(0.0); q2s.append(0.0); q3s.append(0.0)
            continue
        q1, q2, q3 = _quartiles(vals)
        q1s.append(round(q1, 2)); q2s.append(round(q2, 2)); q3s.append(round(q3, 2))
    return {"q1": q1s, "q2": q2s, "q3": q3s}


def zone(value: float, q1: float, q2: float, q3: float) -> str:
    """Zone for a weekly count. Zero cases against an all-zero channel is 'exito'."""
    if value > q3:
        return "epidemia"
    if value > q2:
        return "alerta"
    if value >= q1 and value > 0:
        return "seguridad"
    return "exito"
