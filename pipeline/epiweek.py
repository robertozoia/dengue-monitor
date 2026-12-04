"""Epidemiological week (semana epidemiológica, SE) calendar.

Peru's CDC-MINSA uses the same rule as the US CDC (MMWR weeks): weeks run
Sunday-Saturday, and SE 1 is the first week of January that contains at least
four days of the new year. Some years therefore have 53 weeks (e.g. 2020, 2025).
"""
from __future__ import annotations

from datetime import date, timedelta


def year_start(year: int) -> date:
    """Sunday on which SE 1 of `year` begins."""
    jan1 = date(year, 1, 1)
    # Python: Monday=0 ... Sunday=6. Days since the previous Sunday:
    since_sunday = (jan1.weekday() + 1) % 7
    first_sunday = jan1 - timedelta(days=since_sunday)
    # If Jan 1 falls Thu/Fri/Sat, that week belongs to the previous year.
    if since_sunday >= 4:
        first_sunday += timedelta(days=7)
    return first_sunday


def weeks_in_year(year: int) -> int:
    return (year_start(year + 1) - year_start(year)).days // 7


def week_start(year: int, week: int) -> date:
    if not 1 <= week <= weeks_in_year(year):
        raise ValueError(f"SE {week} does not exist in {year}")
    return year_start(year) + timedelta(weeks=week - 1)


def week_end(year: int, week: int) -> date:
    return week_start(year, week) + timedelta(days=6)


def epiweek(d: date) -> tuple[int, int]:
    """(year, week) of the epidemiological week containing date `d`."""
    year = d.year
    if d < year_start(year):
        year -= 1
    elif d >= year_start(year + 1):
        year += 1
    return year, (d - year_start(year)).days // 7 + 1
