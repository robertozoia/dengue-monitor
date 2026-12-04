from datetime import date

import pytest

from pipeline.epiweek import epiweek, week_end, week_start, weeks_in_year


def test_known_minsa_cutoff():
    # CDC Sala: "Fecha de corte 21-11-2026 (SE 46)"
    assert week_end(2026, 46) == date(2026, 11, 21)
    assert epiweek(date(2026, 11, 21)) == (2026, 46)


@pytest.mark.parametrize("year,start", [
    (2024, date(2023, 12, 31)),  # Jan 1 2024 is Monday
    (2025, date(2024, 12, 29)),  # Wednesday
    (2026, date(2026, 1, 4)),    # Thursday -> Jan 1-3 belong to 2025 SE 53
])
def test_year_start(year, start):
    assert week_start(year, 1) == start


def test_53_week_years_match_csv():
    # The open-data CSV has SE 53 in 2020 and 2025 only (recent years).
    assert weeks_in_year(2020) == 53 and weeks_in_year(2025) == 53
    assert weeks_in_year(2024) == 52 and weeks_in_year(2026) == 52


def test_new_year_boundary():
    assert epiweek(date(2026, 1, 1)) == (2025, 53)
    assert epiweek(date(2024, 12, 30)) == (2025, 1)


def test_invalid_week():
    with pytest.raises(ValueError):
        week_start(2026, 53)
