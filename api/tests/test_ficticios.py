from app.carga import leer_csv
from app.ficticios import a_csv, generar


def test_siempre_da_lo_mismo_y_se_carga_sin_errores():
    empresas = generar()
    assert empresas == generar()
    assert [len(e) for e in empresas.values()] == [10, 30, 50, 100]
    for equipos in empresas.values():
        lectura = leer_csv(a_csv(equipos).encode())
        assert not lectura.errores and len(lectura.equipos) == len(equipos)
