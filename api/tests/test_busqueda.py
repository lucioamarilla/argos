import uuid

import pytest
from sqlalchemy import text

from app.busqueda import buscar
from app.db import CENTRAL, fijar_empresa

CVE = "CVE-1999-9998"   # no corresponde a ningún producto de Argos


def empresa(conexion):
    eid = uuid.uuid4()
    fijar_empresa(conexion, eid)
    conexion.execute(text("INSERT INTO empresas VALUES (:e, 'Prueba')"), {"e": eid})
    return eid


def test_lo_que_no_esta_se_encola_una_sola_vez(conectar):
    central, usuarios = conectar(CENTRAL), conectar()
    eid = empresa(usuarios)
    assert buscar(central, usuarios, eid, CVE)["estado"] == "buscando"
    assert buscar(central, usuarios, eid, CVE.lower())["estado"] == "buscando"
    assert usuarios.execute(text("SELECT count(*) FROM cola_busquedas")).scalar_one() == 1


def test_un_error_reciente_es_no_lo_se(conectar):
    central, usuarios = conectar(CENTRAL), conectar()
    eid = empresa(usuarios)
    usuarios.execute(text(
        "INSERT INTO cola_busquedas (empresa_id, cve_id, estado, resuelta) "
        "VALUES (:e, :c, 'error', now())"), {"e": eid, "c": CVE})
    assert buscar(central, usuarios, eid, CVE)["estado"] == "no_lo_se"


def test_rechaza_lo_que_no_es_un_cve(conectar):
    with pytest.raises(ValueError):
        buscar(conectar(CENTRAL), conectar(), uuid.uuid4(), "'; DROP TABLE x")


def test_la_api_no_escribe_las_reglas(conectar):
    with pytest.raises(Exception, match="permission denied"):
        conectar(CENTRAL, "api").execute(text("DELETE FROM reglas"))
