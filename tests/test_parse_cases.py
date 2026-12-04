import pytest

from pipeline.parse_cases import ParseError, age_group, parse_line


def test_malformed_quote_in_locality():
    line = 'LORETO,MAYNAS,PUNCHANA,"PSJE. VICTORIA N"51","DENGUE SIN SIGNOS DE ALARMA",2004,39,A97.0,P,16,160108,,21,A,M\n'
    r = parse_line(line)
    assert (r["ubigeo"], r["ano"], r["semana"], r["tipo_dx"], r["sexo"]) == ("160108", 2004, 39, "P", "M")
    assert r["distrito"] == "PUNCHANA"


def test_locality_with_commas():
    line = 'LIMA,LIMA,ATE,"HUAYCAN, ZONA Z, MZ 3","DENGUE GRAVE",2024,10,A97.2,C,53,150103,,40,A,F'
    r = parse_line(line)
    assert (r["ubigeo"], r["diagnostic"], r["edad"]) == ("150103", "A97.2", "40")


def test_rejects_bad_ubigeo():
    with pytest.raises(ParseError):
        parse_line('LIMA,LIMA,ATE,X,"DENGUE",2024,10,A97.0,C,53,15010,,40,A,F')


@pytest.mark.parametrize("edad,tipo,grp", [
    ("5", "M", "nino"), ("11", "A", "nino"), ("12", "A", "adolescente"),
    ("29", "A", "joven"), ("59", "A", "adulto"), ("60", "A", "adulto_mayor"), ("", "A", "desconocido"),
])
def test_age_groups(edad, tipo, grp):
    assert age_group(edad, tipo) == grp
