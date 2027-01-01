from fastapi.testclient import TestClient

import pytest

from app import main
from app.cabeceras import CSP, FIJAS


def test_salud_ok():
    r = TestClient(main.app).get("/salud")
    assert r.status_code == 200
    assert r.json()["estado"] == "ok"
    assert set(r.json()["bases"].values()) == {"ok"}


def test_salud_no_dice_ok_si_una_base_no_responde(monkeypatch):
    monkeypatch.setattr(main, "responde", lambda base: base == main.USUARIOS)
    r = TestClient(main.app).get("/salud")
    assert r.status_code == 503
    assert r.json()["estado"] == "error"


def _con_cabeceras(r, estado):
    assert r.status_code == estado
    assert r.headers["content-security-policy"] == CSP
    for nombre, valor in FIJAS.items():
        assert r.headers.get_list(nombre) == [valor]


@pytest.mark.parametrize("estado, metodo, ruta, opciones", [
    (200, "GET", "/salud", {}),
    (401, "GET", "/resumen", {}),
    (413, "POST", "/sesion", {"content": b" " * 100_000}),
    (400, "GET", "/salud", {"headers": {"host": "ajeno.test"}}),
])
def test_cabeceras_de_seguridad_en_todas_las_respuestas(estado, metodo, ruta, opciones):
    _con_cabeceras(TestClient(main.app).request(metodo, ruta, **opciones), estado)


def test_un_error_inesperado_tambien_lleva_cabeceras(monkeypatch):
    def romper(base):
        raise RuntimeError("roto")

    monkeypatch.setattr(main, "responde", romper)
    cliente = TestClient(main.app, raise_server_exceptions=False)
    _con_cabeceras(cliente.get("/salud"), 500)
