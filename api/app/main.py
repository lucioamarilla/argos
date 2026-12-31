import logging
import uuid
from contextlib import contextmanager
from functools import cache

from fastapi import FastAPI, HTTPException, Response
from sqlalchemy import text

from app import consultas
from app.busqueda import buscar
from app.db import CENTRAL, USUARIOS, fijar_empresa, motor
from app.lectores import es_cve

app = FastAPI(title="Argos")
log = logging.getLogger("argos")


@cache
def motor_api(base: str):
    return motor(base, "api")


@contextmanager
def transaccion(base: str):
    with motor_api(base).begin() as conexion:
        yield conexion


@contextmanager
def de_empresa(empresa_id: uuid.UUID):
    """(central, usuarios) limitada a la empresa. 404 si la empresa no existe."""
    with transaccion(CENTRAL) as central, transaccion(USUARIOS) as usuarios:
        fijar_empresa(usuarios, empresa_id)
        if usuarios.execute(text("SELECT 1 FROM empresas")).first() is None:
            raise HTTPException(404, "No existe la empresa")
        yield central, usuarios


def responde(base: str) -> bool:
    try:
        with motor_api(base).connect() as conexion:
            conexion.execute(text("SELECT 1"))
        return True
    except Exception:
        log.exception("No se pudo consultar %s", base)
        return False


@app.get("/salud")
def salud(respuesta: Response):
    bases = {base: "ok" if responde(base) else "no responde" for base in (CENTRAL, USUARIOS)}
    bien = all(v == "ok" for v in bases.values())
    respuesta.status_code = 200 if bien else 503
    return {"estado": "ok" if bien else "error", "bases": bases}


def _o_404(ficha: dict | None, que: str) -> dict:
    if ficha is None:
        raise HTTPException(404, f"No existe {que}")
    return ficha


@app.get("/empresas/{empresa_id}/programas/{programa_id}")
def programa(empresa_id: uuid.UUID, programa_id: uuid.UUID):
    with de_empresa(empresa_id) as (central, usuarios):
        return _o_404(consultas.estado_programa(central, usuarios, programa_id), "el programa")


@app.get("/empresas/{empresa_id}/equipos/{equipo_id}")
def equipo(empresa_id: uuid.UUID, equipo_id: uuid.UUID):
    with de_empresa(empresa_id) as (central, usuarios):
        return _o_404(consultas.estado_equipo(central, usuarios, equipo_id), "el equipo")


@app.get("/empresas/{empresa_id}/grupos/{grupo_id}")
def grupo(empresa_id: uuid.UUID, grupo_id: uuid.UUID):
    with de_empresa(empresa_id) as (central, usuarios):
        return _o_404(consultas.resumen_grupo(central, usuarios, grupo_id), "el grupo")


@app.get("/empresas/{empresa_id}/cve/{cve}")
def cve(empresa_id: uuid.UUID, cve: str):
    """Datos del CVE (si faltan, los pide a la sincronización) y a qué PC afecta."""
    cve = cve.strip().upper()
    if not es_cve(cve):
        raise HTTPException(422, "No es un identificador CVE válido")
    with de_empresa(empresa_id) as (central, usuarios):
        return buscar(central, usuarios, empresa_id, cve) | {
            "impacto": consultas.impacto_cve(central, usuarios, cve)}
