import uuid
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app import consultas, main
from app.db import CENTRAL, fijar_empresa
from app.evaluacion import Datos, Regla

CVE = "CVE-1999-9997"   # inventado: las reglas se ponen en la prueba
HOY = datetime.now(timezone.utc)


def datos(dia=HOY):
    reglas = [Regla(CVE, "cvelist", "rango", "chrome", hasta="120.0.0.10")]
    return Datos(reglas, {"cvelist": dia, "kev": dia}, kev={CVE})


@pytest.fixture
def api(conectar, monkeypatch):
    """La API sobre transacciones que se deshacen, con reglas de prueba."""
    central, usuarios = conectar(CENTRAL, "sync"), conectar()
    central.execute(text(
        "INSERT INTO fuentes (fuente_id, nombre) VALUES ('cvelist', 'x') ON CONFLICT DO NOTHING"))
    central.execute(text(
        "INSERT INTO reglas (fuente_id, lote, cve_id, tipo, producto, hasta) VALUES "
        "('cvelist', 'prueba', :c, 'rango', 'chrome', '120.0.0.10')"), {"c": CVE})

    @contextmanager
    def transaccion(base):
        yield central if base == CENTRAL else usuarios

    monkeypatch.setattr(main, "transaccion", transaccion)
    monkeypatch.setattr(consultas, "cargar_datos", lambda *_: datos())
    return TestClient(main.app), usuarios


def cargar(usuarios, *equipos):
    """Cada equipo es una lista de (nombre, versión). Devuelve los ids."""
    e, g = uuid.uuid4(), uuid.uuid4()
    fijar_empresa(usuarios, e)
    usuarios.execute(text("INSERT INTO empresas VALUES (:e, 'Prueba')"), {"e": e})
    usuarios.execute(text("INSERT INTO grupos VALUES (:g, :e, 'Grupo')"), {"g": g, "e": e})
    ids = []
    for n, programas in enumerate(equipos):
        q = uuid.uuid4()
        ids.append(q)
        usuarios.execute(text(
            "INSERT INTO equipos VALUES (:q, :e, :g, :i, :i, 'windows 11', '25H2')"),
            {"q": q, "e": e, "g": g, "i": f"pc-{n}"})
        for nombre, version in programas:
            usuarios.execute(text(
                "INSERT INTO programas_instalados (empresa_id, equipo_id, nombre_original, version)"
                " VALUES (:e, :q, :n, :v)"), {"e": e, "q": q, "n": nombre, "v": version})
    return e, g, ids


VIEJO = ("Google Chrome", "120.0.0.9")
AL_DIA = ("Google Chrome", "120.0.0.10")


def test_el_grupo_resume_y_la_pc_toma_el_peor(api):
    cliente, usuarios = api
    e, g, _ = cargar(usuarios, [AL_DIA], [VIEJO, ("Programa raro", "1")], [])
    r = cliente.get(f"/empresas/{e}/grupos/{g}").json()
    assert r["estado"] == "alerta"
    assert r["por_estado"] == {
        "alerta": 1, "desactualizado": 0, "no_lo_se": 1, "sin_fallas_conocidas": 1}
    assert r["urgentes"][0] == {"cve": CVE, "en_kev": True, "epss": None, "equipos": 1}
    assert r["no_reconocidos"] == [{"nombre": "Programa raro", "instalaciones": 1}]


def test_pc_y_programa_explican_por_que(api):
    cliente, usuarios = api
    e, _, (q,) = cargar(usuarios, [VIEJO])
    pc = cliente.get(f"/empresas/{e}/equipos/{q}").json()
    programa = pc["programas"][0]
    assert programa["fallas"][0]["corrige"] == "120.0.0.10"
    assert pc["sistema"]["soporte"] == "con_soporte"
    otra = cliente.get(f"/empresas/{e}/programas/{programa['programa_id']}").json()
    assert otra["estado"] == "alerta"


@pytest.mark.parametrize("programas, esperado", [
    ([VIEJO], "si"),
    ([AL_DIA], "no"),
    ([AL_DIA, ("Programa raro", "1")], "no_lo_se"),
    ([("Google Chrome", "")], "no_lo_se"),
    ([], "no_lo_se"),
])
def test_nos_afecta(api, programas, esperado):
    cliente, usuarios = api
    e, _, _ = cargar(usuarios, programas)
    assert cliente.get(f"/empresas/{e}/cve/{CVE}").json()["impacto"]["afecta"] == esperado


def test_con_la_fuente_vencida_no_se_descarta(api, monkeypatch):
    cliente, usuarios = api
    monkeypatch.setattr(consultas, "cargar_datos",
                        lambda *_: datos(HOY - timedelta(days=30)))
    e, _, _ = cargar(usuarios, [AL_DIA])
    assert cliente.get(f"/empresas/{e}/cve/{CVE}").json()["impacto"]["afecta"] == "no_lo_se"


def test_lo_de_otra_empresa_no_existe(api):
    cliente, usuarios = api
    _, grupo_ajeno, (equipo_ajeno,) = cargar(usuarios, [VIEJO])
    e, _, _ = cargar(usuarios, [AL_DIA])
    assert cliente.get(f"/empresas/{e}/grupos/{grupo_ajeno}").status_code == 404
    assert cliente.get(f"/empresas/{e}/equipos/{equipo_ajeno}").status_code == 404
    assert cliente.get(f"/empresas/{uuid.uuid4()}/cve/{CVE}").status_code == 404
    assert cliente.get(f"/empresas/{e}/cve/nada").status_code == 422


def test_resumen_de_empresa_y_que_actualizar(api):
    cliente, usuarios = api
    e, _, (_, q) = cargar(usuarios, [AL_DIA], [VIEJO])
    r = cliente.get(f"/empresas/{e}/resumen").json()
    assert r["por_estado"]["alerta"] == 1 and r["grupos"][0]["equipos_total"] == 2
    accion = r["acciones"][0]
    assert (accion["producto"], accion["estado"]) == ("chrome", "alerta")
    assert [x["equipo_id"] for x in accion["equipos"]] == [str(q)]
    programa = cliente.get(f"/empresas/{e}/equipos/{q}").json()["programas"][0]
    assert (programa["actualizar_a"], programa["kev_total"]) == ("120.0.0.10", 1)


def test_un_host_ajeno_no_entra(api):
    cliente, _ = api
    assert cliente.get("/salud", headers={"host": "malo.example"}).status_code == 400
