from pipeline.names import norm


def test_norm():
    assert norm("Breña") == "BRENA" == norm("BREÑA")
    assert norm("Huarochirí") == norm("HUAROCHIRI")
    assert norm("  San  Juan de Lurigancho ") == "SAN JUAN DE LURIGANCHO"
def test_alias():
    assert norm("AYAUCA") == norm("Allauca")
