from pipeline.endemic import channel, reference_years, zone


def test_reference_years_excludes_epidemic_and_missing():
    assert reference_years(2026, 7, {2023, 2024}, set(range(2000, 2026))) == [2019, 2020, 2021, 2022, 2025]
    assert reference_years(2026, 3, set(), {2024}) == [2024]


def test_channel_quartiles_and_week53_fallback():
    series = {2019: [1] * 52, 2020: [2] * 53, 2021: [3] * 52, 2022: [4] * 52, 2025: [5] * 53}
    ch = channel(series, 2026, [2019, 2020, 2021, 2022, 2025])
    assert len(ch["q2"]) == 52
    assert (ch["q1"][0], ch["q2"][0], ch["q3"][0]) == (2, 3, 4)
    ch53 = channel(series, 2025, [2019, 2021])  # 2025 has 53 weeks; 2019/2021 fall back to SE 52
    assert len(ch53["q2"]) == 53 and ch53["q2"][52] == 2


def test_missing_year_counts_as_zero():
    ch = channel({2021: [8] * 52}, 2026, [2021, 2022])
    assert ch["q2"][0] == 4


def test_zones():
    assert zone(0, 0, 0, 0) == "exito"
    assert zone(1, 0, 0, 0) == "epidemia"
    assert zone(3, 2, 4, 6) == "seguridad"
    assert zone(5, 2, 4, 6) == "alerta"
    assert zone(7, 2, 4, 6) == "epidemia"
    assert zone(1, 2, 4, 6) == "exito"
