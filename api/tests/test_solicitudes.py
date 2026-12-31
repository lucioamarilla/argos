"""Pedir acceso, confirmar el correo, aprobar y elegir la clave."""
import re
import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app import correo, cuentas, main, solicitudes
from app.db import USUARIOS, fijar_empresa, motor
from test_login import CLAVE, entrar, nueva_cuenta

REVISION = "revision@prueba.test"


@pytest.fixture
def buzon(monkeypatch):
    for nombre, valor in (("ARGOS_SMTP_HOST", "x"), ("ARGOS_CORREO_ORIGEN", "argos@prueba.test"),
                          ("ARGOS_CORREO_REVISION", REVISION), ("ARGOS_URL", "http://127.0.0.1:8000")):
        monkeypatch.setenv(nombre, valor)
    enviados = []
    monkeypatch.setattr(correo, "enviar", lambda *m: enviados.append(m))
    for almacen in (cuentas._fallos, solicitudes._por_ip, solicitudes._por_correo):
        almacen.clear()
    yield enviados
    api = motor(USUARIOS, "api")
    with api.begin() as c:
        c.execute(text("SELECT set_config('app.solicitudes', 'si', true)"))
        filas = c.execute(text("DELETE FROM solicitudes WHERE correo LIKE '%@pedido.test' "
                               "RETURNING empresa_id")).scalars().all()
    for empresa_id in filas:
        with api.begin() as c:
            fijar_empresa(c, empresa_id)
            c.execute(text("DELETE FROM empresas"))
    api.dispose()


def pedir(direccion, empresa=None):
    solicitudes._por_ip.clear()
    return TestClient(main.app).post("/solicitudes", json={
        "nombre": "Ana", "correo": direccion, "empresa": empresa or f"Pedida {uuid.uuid4()}"})


def confirmar(direccion, codigo):
    return TestClient(main.app).post("/solicitudes/confirmar",
                                     json={"correo": direccion, "codigo": codigo})


def nueva():
    return f"{uuid.uuid4().hex}@pedido.test"


def codigo_de(mensaje):
    return re.search(r"\b\d{6}\b", mensaje[2]).group()


def token_de(mensaje):
    return mensaje[2].rsplit("clave-nueva/", 1)[1].strip()


def revisor_de(empresa_id):
    direccion = nueva_cuenta(empresa_id)
    api = motor(USUARIOS, "api")
    with api.begin() as c:
        fijar_empresa(c, empresa_id)
        c.execute(text("UPDATE cuentas SET revisor = true WHERE correo = :c"), {"c": direccion})
    api.dispose()
    return entrar(direccion)


def pendiente(buzon, revisor, direccion, empresa=None):
    assert pedir(direccion, empresa).status_code == 202
    assert confirmar(direccion, codigo_de(buzon[-1])).status_code == 200
    return next(s for s in revisor.get("/solicitudes").json() if s["correo"] == direccion)


def elegir(token, clave=CLAVE):
    return TestClient(main.app).post("/clave-nueva", json={"token": token, "clave": clave})


def test_el_circuito_completo(buzon, empresa_confirmada):
    revisor = revisor_de(empresa_confirmada())
    direccion = nueva()
    s = pendiente(buzon, revisor, direccion)
    assert buzon[-1][0] == REVISION and direccion in buzon[-1][2]
    # Antes de aprobar no hay cuenta.
    assert TestClient(main.app).post("/sesion", json={
        "correo": direccion, "clave": CLAVE}).status_code == 401
    assert revisor.post(f"/solicitudes/{s['solicitud_id']}/aprobar").status_code == 200
    token = token_de(buzon[-1])
    assert elegir(token, "corta").status_code == 422      # no gasta el enlace
    abierto = entrar(revisor.get("/sesion").json()["correo"])
    assert abierto.post("/clave-nueva", json={"token": token, "clave": CLAVE}).status_code == 200
    assert abierto.get("/sesion").status_code == 401      # no queda adentro de la otra cuenta
    assert elegir(token).status_code == 422               # ya se usó
    cliente = entrar(direccion)
    quien = cliente.get("/sesion").json()
    assert (quien["rol"], quien["revisor"], quien["empresa"]) == ("administrador", False, s["empresa"])
    assert cliente.get("/resumen").json()["equipos_total"] == 0
    assert cliente.get("/solicitudes").status_code == 403
    assert revisor.post(f"/solicitudes/{s['solicitud_id']}/aprobar").status_code == 404
    assert revisor.post(f"/solicitudes/{s['solicitud_id']}/enlace").status_code == 409


def test_un_administrador_comun_no_revisa(buzon, empresa_confirmada):
    admin = entrar(nueva_cuenta(empresa_confirmada()))
    assert admin.get("/solicitudes").status_code == 403
    for accion in ("aprobar", "rechazar", "enlace"):
        assert admin.post(f"/solicitudes/{uuid.uuid4()}/{accion}").status_code == 403


def test_codigo_malo_vencido_o_probado_muchas_veces(buzon):
    direccion = nueva()
    pedir(direccion)
    bueno = codigo_de(buzon[-1])
    malo = f"{(int(bueno) + 1) % 10**6:06d}"
    for _ in range(solicitudes.INTENTOS_CODIGO):
        assert confirmar(direccion, malo).status_code == 422
    assert confirmar(direccion, bueno).status_code == 422
    pedir(direccion)                                       # un código nuevo vuelve a servir
    bueno = codigo_de(buzon[-1])
    api = motor(USUARIOS, "api")
    with api.begin() as c:
        c.execute(text("SELECT set_config('app.solicitudes', 'si', true)"))
        c.execute(text("UPDATE solicitudes SET vence = now() WHERE correo = :c"), {"c": direccion})
    api.dispose()
    assert confirmar(direccion, bueno).status_code == 422
    assert not [m for m in buzon if m[0] == REVISION]


def test_no_revela_si_el_correo_tiene_cuenta(buzon, empresa_confirmada):
    conocida = nueva_cuenta(empresa_confirmada())
    una, otra = pedir(conocida), pedir(nueva())
    assert (una.status_code, una.json()) == (otra.status_code, otra.json())
    assert "ya tenés una cuenta" in buzon[0][1]


def test_no_se_entra_a_una_empresa_que_ya_existe(buzon, empresa_confirmada):
    e = empresa_confirmada("Ajena")
    revisor = revisor_de(e)
    nombre = revisor.get("/sesion").json()["empresa"]
    s = pendiente(buzon, revisor, nueva(), nombre.upper())
    assert s["empresa_existe"]
    assert revisor.post(f"/solicitudes/{s['solicitud_id']}/aprobar").status_code == 409


def test_rechazar_y_enlace_vencido_o_reenviado(buzon, empresa_confirmada):
    revisor = revisor_de(empresa_confirmada())
    s = pendiente(buzon, revisor, nueva())
    assert revisor.post(f"/solicitudes/{s['solicitud_id']}/rechazar").status_code == 200
    assert revisor.post(f"/solicitudes/{s['solicitud_id']}/aprobar").status_code == 404

    s = pendiente(buzon, revisor, nueva())
    revisor.post(f"/solicitudes/{s['solicitud_id']}/aprobar")
    viejo = token_de(buzon[-1])
    assert revisor.post(f"/solicitudes/{s['solicitud_id']}/enlace").status_code == 200
    nuevo = token_de(buzon[-1])
    assert elegir(viejo).status_code == 422
    empresa_id = uuid.UUID(nuevo.split(".")[0])
    api = motor(USUARIOS, "api")
    with api.begin() as c:
        fijar_empresa(c, empresa_id)
        c.execute(text("UPDATE enlaces SET vence = now()"))
    api.dispose()
    assert elegir(nuevo).status_code == 422


def test_sin_correo_configurado_el_registro_esta_apagado(monkeypatch):
    monkeypatch.delenv("ARGOS_SMTP_HOST", raising=False)
    assert TestClient(main.app).get("/registro").json() == {"disponible": False}
    assert pedir(nueva()).status_code == 503


def test_tope_de_pedidos_por_direccion_y_si_falla_el_correo_no_queda_nada(buzon, monkeypatch):
    cliente = TestClient(main.app)
    solicitudes._por_ip.clear()
    respuestas = [cliente.post("/solicitudes", json={
        "nombre": "Ana", "correo": nueva(), "empresa": "E"}).status_code
        for _ in range(cuentas.INTENTOS + 1)]
    assert respuestas[-1] == 429 and set(respuestas[:-1]) == {202}

    def falla(*_):
        raise correo.NoSePudo
    monkeypatch.setattr(correo, "enviar", falla)
    direccion = nueva()
    assert pedir(direccion).status_code == 502
    api = motor(USUARIOS, "api")
    with api.begin() as c:
        c.execute(text("SELECT set_config('app.solicitudes', 'si', true)"))
        assert not c.execute(text("SELECT count(*) FROM solicitudes WHERE correo = :c"),
                             {"c": direccion}).scalar_one()
    api.dispose()
