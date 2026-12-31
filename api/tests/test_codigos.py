"""Códigos por correo: navegador nuevo, clave olvidada, cambios y equipos."""
import re
import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app import correo, main
from app.db import USUARIOS, fijar_empresa, motor
from test_login import CLAVE, CSV, entrar, limpiar_frenos, nueva_cuenta, subir

OTRA_CLAVE = "otra-clave-de-prueba-larga"


@pytest.fixture
def buzon(monkeypatch):
    monkeypatch.setenv("ARGOS_SMTP_HOST", "x")
    monkeypatch.setenv("ARGOS_CORREO_ORIGEN", "argos@prueba.test")
    enviados = []
    monkeypatch.setattr(correo, "enviar", lambda *m: enviados.append(m))
    limpiar_frenos()
    yield enviados
    limpiar_frenos()


def codigo(buzon):
    return re.search(r"\b\d{6}\b", buzon[-1][2]).group()


def malo(bueno):
    return f"{(int(bueno) + 1) % 10**6:06d}"


def adentro(direccion, buzon, clave=CLAVE, cliente=None):
    cliente = cliente or TestClient(main.app)
    datos = {"correo": direccion, "clave": clave}
    r = cliente.post("/sesion", json=datos)
    if r.json().get("codigo_requerido"):
        r = cliente.post("/sesion", json=datos | {"codigo": codigo(buzon)})
    assert r.status_code == 200, r.text
    cliente.headers["X-CSRF-Token"] = r.json()["csrf"]
    return cliente


def vencer(empresa_id):
    api = motor(USUARIOS, "api")
    with api.begin() as c:
        fijar_empresa(c, empresa_id)
        c.execute(text("UPDATE codigos SET vence = now()"))
    api.dispose()


def test_navegador_nuevo_pide_codigo_y_el_conocido_no(buzon, empresa_confirmada):
    e = empresa_confirmada()
    direccion = nueva_cuenta(e)
    cliente, datos = TestClient(main.app), {"correo": direccion, "clave": CLAVE}
    assert cliente.post("/sesion", json=datos).json() == {"codigo_requerido": True}
    assert cliente.get("/resumen").status_code == 401 and buzon[-1][0] == direccion
    bueno = codigo(buzon)
    assert cliente.post("/sesion", json=datos | {"codigo": malo(bueno)}).status_code == 422
    assert cliente.post("/sesion", json=datos | {"codigo": bueno}).status_code == 200
    enviados = len(buzon)
    assert cliente.post("/sesion", json=datos).json()["correo"] == direccion   # ya lo conoce
    assert len(buzon) == enviados
    # El código ya usado no sirve en otro navegador.
    otro = TestClient(main.app).post("/sesion", json=datos | {"codigo": bueno})
    assert otro.status_code == 422


def test_codigo_vencido_probado_de_mas_o_de_otra_cuenta(buzon, empresa_confirmada):
    e = empresa_confirmada()
    una, otra = nueva_cuenta(e), nueva_cuenta(empresa_confirmada())
    pedir = lambda d, c="": TestClient(main.app).post(
        "/sesion", json={"correo": d, "clave": CLAVE, "codigo": c})
    pedir(una)
    viejo = codigo(buzon)
    vencer(e)
    assert pedir(una, viejo).status_code == 422
    limpiar_frenos()
    pedir(una)
    de_una = codigo(buzon)
    pedir(otra)
    if de_una != codigo(buzon):
        assert pedir(otra, de_una).status_code == 422
    for _ in range(5):
        limpiar_frenos()
        pedir(una, malo(de_una))
    limpiar_frenos()
    assert pedir(una, de_una).status_code == 422


def test_no_se_mandan_codigos_sin_tope(buzon, empresa_confirmada):
    direccion = nueva_cuenta(empresa_confirmada())
    datos = {"correo": direccion, "clave": CLAVE}
    estados = [TestClient(main.app).post("/sesion", json=datos).status_code for _ in range(6)]
    assert estados == [200] * 5 + [429] and len(buzon) == 5


def test_clave_olvidada(buzon, empresa_confirmada):
    direccion = nueva_cuenta(empresa_confirmada())
    abierta = adentro(direccion, buzon)
    buzon.clear()
    cliente = TestClient(main.app)
    una = cliente.post("/recuperar", json={"correo": direccion})
    nadie = cliente.post("/recuperar", json={"correo": "nadie@prueba.test"})
    assert (una.status_code, una.json()) == (nadie.status_code, nadie.json()) == (202, {"enviado": True})
    assert [m[0] for m in buzon] == [direccion]
    datos = {"correo": direccion, "codigo": codigo(buzon), "nueva": "corta"}
    assert cliente.post("/recuperar/confirmar", json=datos).status_code == 422
    datos["nueva"] = OTRA_CLAVE                            # la clave corta no gastó el código
    assert cliente.post("/recuperar/confirmar", json=datos).status_code == 200
    assert cliente.post("/recuperar/confirmar", json=datos).status_code == 422
    assert abierta.get("/resumen").status_code == 401      # las sesiones de antes caen
    adentro(direccion, buzon, OTRA_CLAVE)


def test_cambiar_clave_y_correo_pide_codigo(buzon, empresa_confirmada):
    direccion = nueva_cuenta(empresa_confirmada())
    cliente = adentro(direccion, buzon)
    cambio = {"actual": CLAVE, "nueva": OTRA_CLAVE}
    assert cliente.put("/sesion/clave", json=cambio).json() == {"codigo_requerido": True}
    r = cliente.put("/sesion/clave", json=cambio | {"codigo": codigo(buzon)})
    assert r.status_code == 200
    cliente.headers["X-CSRF-Token"] = r.json()["csrf"]

    nuevo = f"{uuid.uuid4().hex}@prueba.test"
    r = cliente.put("/sesion/correo", json={"correo": nuevo, "clave": OTRA_CLAVE})
    assert r.status_code == 200 and buzon[-1][0] == nuevo
    r = cliente.post("/sesion/correo/confirmar", json={"codigo": codigo(buzon)})
    assert r.json()["correo"] == nuevo and buzon[-1][0] == direccion   # aviso al anterior
    cliente.headers["X-CSRF-Token"] = r.json()["csrf"]
    acciones = [a["accion"] for a in cliente.get("/actividad").json()]
    assert acciones[:2] == ["Cambió su correo", "Cambió su clave"]


def test_renombrar_y_borrar_equipos(empresa_confirmada):
    e = empresa_confirmada()
    admin, lector = entrar(nueva_cuenta(e)), entrar(nueva_cuenta(e, "lectura"))
    ajeno = entrar(nueva_cuenta(empresa_confirmada()))
    assert subir(admin, "PC-1").status_code == 200
    grupo = admin.get("/grupos").json()[0]["grupo_id"]
    pc = admin.get(f"/grupos/{grupo}").json()["equipos"][0]["equipo_id"]

    for cliente, estado in ((lector, 403), (ajeno, 404)):
        assert cliente.patch(f"/equipos/{pc}", json={"nombre": "x"}).status_code == estado
        assert cliente.delete(f"/equipos/{pc}").status_code == estado
    assert lector.get("/actividad").status_code == 403

    assert admin.patch(f"/equipos/{pc}", json={"nombre": "Recepción"}).status_code == 200
    subir(admin, "PC-1")                                   # el inventario no pisa el nombre
    assert admin.get(f"/equipos/{pc}").json()["nombre"] == "Recepción"
    assert admin.delete(f"/equipos/{pc}").status_code == 204
    assert admin.get(f"/equipos/{pc}").status_code == 404
    assert admin.get("/resumen").json()["equipos_total"] == 0
    assert admin.get("/actividad").json()[0]["accion"] == "Borró un equipo"
    assert [a["accion"] for a in ajeno.get("/actividad").json()] == []
