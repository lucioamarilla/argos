import itertools
import shutil
import subprocess

import pytest

from app.versiones import comparar_dpkg, numerica


def test_no_compara_como_texto():
    assert numerica("9.0") < numerica("10.0")
    assert comparar_dpkg("9.0", "10.0") == -1


def test_numerica_completa_con_ceros_y_saca_la_arquitectura():
    assert numerica("24.09") == numerica("24.9.0")
    assert numerica("24.08 (x64)") == numerica("24.08")


@pytest.mark.parametrize("texto", ["", None, "abc", "1.2b", "1..2", "v1.0", "9" * 200])
def test_ilegible_es_none(texto):
    assert numerica(texto) is None


# dpkg acepta "1.2b" o "1..2": son versiones de paquete válidas.
@pytest.mark.parametrize("texto", ["", None, "abc", "v1.0", "1.0 beta", "9" * 200])
def test_paquete_ilegible_es_none(texto):
    assert comparar_dpkg(texto, "1.0") is None


def test_segmentos_minimos():
    assert numerica("124", 4) is None


VERSIONES = [
    "1.0", "1.0-1", "1.0~rc1", "1.0+dfsg-1", "1:0.9", "2.0", "1.0a", "1.0.1",
    "22.01+dfsg-8", "22.01+dfsg-8+deb12u1", "22.01+really25.01+dfsg-0+deb12u1",
    "23.01+dfsg-11", "23.01+dfsg-11ubuntu0.1~esm1", "128.3.0esr-1~deb12u1",
    "128.3.1esr-1~deb12u1", "1.09", "1.9", "1..2", "1.2b",
]


@pytest.mark.skipif(not shutil.which("dpkg"), reason="sin dpkg")
def test_mismo_orden_que_dpkg():
    for a, b in itertools.product(VERSIONES, repeat=2):
        esperado = next(
            r for op, r in (("lt", -1), ("eq", 0), ("gt", 1))
            if subprocess.run(["dpkg", "--compare-versions", a, op, b]).returncode == 0
        )
        assert comparar_dpkg(a, b) == esperado, (a, b)
