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
    # Windows al día, para que las PC de prueba puedan quedar en verde.
    central.execute(text(
        "INSERT INTO fuentes (fuente_id, nombre, ultimo_exito) VALUES ('msrc', 'x', now()) "
        "ON CONFLICT (fuente_id) DO UPDATE SET ultimo_exito = now()"))
    central.execute(text("DELETE FROM parches_windows WHERE compilacion = 99999"))
    central.execute(text(
        "INSERT INTO parches_windows VALUES ('prueba', :c, 'windows', 99999, 100, current_date)"),
        {"c": "CVE-1999-9998"})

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
            "INSERT INTO equipos (equipo_id, empresa_id, grupo_id, identificador, nombre, sistema,"
            " version_sistema, compilacion) VALUES (:q, :e, :g, :i, :i, 'windows 11', '25H2',"
            " '10.0.99999.100')"),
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


def test_sin_datos_de_parches_la_pc_no_queda_en_verde(api):
    cliente, usuarios = api
    e, _, (q,) = cargar(usuarios, [AL_DIA])
    assert cliente.get(f"/empresas/{e}/equipos/{q}").json()["estado"] == "sin_fallas_conocidas"
    usuarios.execute(text("UPDATE equipos SET compilacion = NULL"))
    pc = cliente.get(f"/empresas/{e}/equipos/{q}").json()
    assert pc["estado"] == "no_lo_se" and "revisión" in pc["sistema"]["motivos"][0]
    usuarios.execute(text("UPDATE equipos SET compilacion = '10.0.99999.99'"))
    pc = cliente.get(f"/empresas/{e}/equipos/{q}").json()
    assert pc["estado"] == "desactualizado"
    assert pc["sistema"]["fallas"][0]["corrige"] == "10.0.99999.100"


def test_la_ficha_del_cve_junta_reglas_paquetes_y_windows(api):
    cliente, usuarios = api
    with main.transaccion(CENTRAL) as central:
        pass
    central.execute(text(
        "INSERT INTO fuentes (fuente_id, nombre) VALUES ('debian', 'x') ON CONFLICT DO NOTHING"))
    central.execute(text(
        "INSERT INTO reglas (fuente_id, lote, cve_id, tipo, producto, ecosistema, paquete, hasta) "
        "VALUES ('debian', 'prueba', :c, 'rango', 'firefox', 'debian:12', 'firefox-esr', '1.0-1')"),
        {"c": CVE})
    central.execute(text(
        "INSERT INTO avisos_paquetes VALUES ('debian', 'debian:12', 'openssl', :c, '3.0-2', NULL)"),
        {"c": CVE})
    central.execute(text(
        "INSERT INTO parches_windows VALUES ('prueba', :c, 'windows', 99999, 100, NULL)"), {"c": CVE})
    e, _, _ = cargar(usuarios, [VIEJO])
    r = cliente.get(f"/empresas/{e}/cve/{CVE}")
    assert r.status_code == 200
    programas = " | ".join(c["programa"] for c in r.json()["ficha"]["correcciones"])
    assert "Paquete openssl en Debian 12" in programas and "compilación 99999" in programas


def test_cargar_dos_veces_queda_en_el_historial(api):
    cliente, usuarios = api
    e, _, _ = cargar(usuarios, [])
    fila = ("identificador;equipo;grupo;sistema;version_sistema;programa;version;origen;compilacion\n"
            "a;PC-A;Ventas;windows 11;25H2;Google Chrome;{};;10.0.99999.100\n")

    def subir(version):
        r = cliente.post(f"/empresas/{e}/carga", content=fila.format(version).encode(),
                         headers={"content-type": "text/csv"})
        assert r.status_code == 200
        return cliente.get(f"/empresas/{e}/historial").json()

    assert [x["tipo"] for x in subir("120.0.0.9")["eventos"]] == ["inicio"]
    h = subir("120.0.0.10")
    corregido = [x for x in h["eventos"] if x["tipo"] == "corregido"]
    assert corregido[0]["nombre"] == "Google Chrome" and corregido[0]["equipos"] == ["PC-A"]
    assert corregido[0]["en_ataques"] == 1 and h["semanas"][-1]["en_ataques"] == 0


def test_un_inventario_viejo_no_queda_en_verde(api):
    cliente, usuarios = api
    e, _, (q,) = cargar(usuarios, [AL_DIA])
    usuarios.execute(text("UPDATE equipos SET fecha_inventario = current_date - 45"))
    pc = cliente.get(f"/empresas/{e}/equipos/{q}").json()
    assert pc["estado"] == "no_lo_se" and pc["viejo"]
    assert cliente.get(f"/empresas/{e}/resumen").json()["sin_noticias"] == 1


def test_actualizar_ahora_deja_un_solo_pedido(api):
    cliente, usuarios = api
    e, _, _ = cargar(usuarios, [])
    for _ in range(2):
        assert cliente.post(f"/empresas/{e}/fuentes/actualizar").status_code == 202
    assert usuarios.execute(text(
        "SELECT count(*) FROM cola_busquedas WHERE cve_id = 'ACTUALIZAR'")).scalar_one() == 1
