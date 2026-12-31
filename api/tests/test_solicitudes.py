"""Crear cuenta: código al correo y elegir la clave."""
import re
import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app import correo, cuentas, main, solicitudes
from app.db import USUARIOS, fijar_empresa, motor
from test_login import CLAVE, entrar, limpiar_frenos, nueva_cuenta


@pytest.fixture
def buzon(monkeypatch):
    for nombre, valor in (("ARGOS_SMTP_HOST", "x"), ("ARGOS_CORREO_ORIGEN", "argos@prueba.test")):
        monkeypatch.setenv(nombre, valor)
    enviados = []
    monkeypatch.setattr(correo, "enviar", lambda *m: enviados.append(m))
    limpiar_frenos()
    yield enviados
    api = motor(USUARIOS, "api")
    with api.begin() as c:
        c.execute(text("SELECT set_config('app.solicitudes', 'si', true)"))
        c.execute(text("DELETE FROM solicitudes WHERE correo LIKE '%@pedido.test'"))
        c.execute(text("SELECT set_config('app.listar_empresas', 'si', true)"))
        filas = c.execute(text("SELECT empresa_id FROM empresas WHERE nombre LIKE 'Pedida %'")).scalars().all()
    for empresa_id in filas:
        with api.begin() as c:
            fijar_empresa(c, empresa_id)
            c.execute(text("DELETE FROM empresas"))
    api.dispose()


def pedir(direccion, empresa=None):
    limpiar_frenos()
    return TestClient(main.app).post("/solicitudes", json={
        "nombre": "Ana", "correo": direccion, "empresa": empresa or f"Pedida {uuid.uuid4()}"})


def confirmar(direccion, codigo):
    return TestClient(main.app).post("/solicitudes/confirmar",
                                     json={"correo": direccion, "codigo": codigo})


def nueva():
    return f"{uuid.uuid4().hex}@pedido.test"


def codigo_de(mensaje):
    return re.search(r"\b\d{6}\b", mensaje[2]).group()


def elegir(token, clave=CLAVE, cliente=None):
    return (cliente or TestClient(main.app)).post("/clave-nueva",
                                                  json={"token": token, "clave": clave})


def token_para(buzon, direccion, empresa=None):
    assert pedir(direccion, empresa).status_code == 202
    return confirmar(direccion, codigo_de(buzon[-1])).json()["token"]


def test_el_circuito_completo(buzon):
    direccion = nueva()
    token = token_para(buzon, direccion)
    assert [m[0] for m in buzon] == [direccion]            # no se le avisa a nadie más
    # Antes de elegir la clave no hay cuenta.
    assert TestClient(main.app).post("/sesion", json={
        "correo": direccion, "clave": CLAVE}).status_code == 401
    assert elegir(token, "corta").status_code == 422       # no gasta el comprobante
    cliente = TestClient(main.app)
    alta = elegir(token, cliente=cliente)
    assert alta.status_code == 200 and alta.json()["rol"] == "administrador"
    assert cliente.get("/resumen").json()["equipos_total"] == 0   # queda adentro
    assert elegir(token).status_code == 422                # ya se usó
    # Con correo configurado, otro navegador pide código.
    otro = TestClient(main.app).post("/sesion", json={"correo": direccion, "clave": CLAVE})
    assert otro.json() == {"codigo_requerido": True}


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


def test_no_revela_si_el_correo_tiene_cuenta(buzon, empresa_confirmada):
    conocida = nueva_cuenta(empresa_confirmada())
    una, otra = pedir(conocida), pedir(nueva())
    assert (una.status_code, una.json()) == (otra.status_code, otra.json())
    assert "ya tenés una cuenta" in buzon[0][1]


def test_no_se_entra_a_una_empresa_que_ya_existe(buzon):
    nombre = f"Pedida {uuid.uuid4()}"
    primero = token_para(buzon, nueva(), nombre)
    otra = token_para(buzon, nueva(), nombre.upper())      # los dos pidieron antes de crear
    assert elegir(primero).status_code == 200
    assert elegir(otra).status_code == 409
    assert pedir(nueva(), nombre).status_code == 409


def test_el_comprobante_vence(buzon):
    direccion = nueva()
    token = token_para(buzon, direccion)
    api = motor(USUARIOS, "api")
    with api.begin() as c:
        c.execute(text("SELECT set_config('app.solicitudes', 'si', true)"))
        c.execute(text("UPDATE solicitudes SET vence = now() WHERE correo = :c"), {"c": direccion})
    api.dispose()
    assert elegir(token).status_code == 422


def test_sin_correo_configurado_el_registro_esta_apagado(monkeypatch):
    monkeypatch.delenv("ARGOS_SMTP_HOST", raising=False)
    assert TestClient(main.app).get("/registro").json() == {"disponible": False, "soporte": ""}
    assert pedir(nueva()).status_code == 503


def test_tope_de_pedidos_por_direccion_y_si_falla_el_correo_no_queda_nada(buzon, monkeypatch):
    cliente = TestClient(main.app)
    limpiar_frenos()
    respuestas = [cliente.post("/solicitudes", json={
        "nombre": "Ana", "correo": nueva(), "empresa": f"Pedida {uuid.uuid4()}"}).status_code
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
