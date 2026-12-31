import json
import logging
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from functools import cache
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.concurrency import run_in_threadpool
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from sqlalchemy import text

from app import carga, consultas, historial, reportes
from app import empresas as empresas_db
from app.busqueda import buscar
from app.db import CENTRAL, USUARIOS, fijar_empresa, motor
from app.lectores import es_cve

app = FastAPI(title="Argos")
log = logging.getLogger("argos")
# Sin login: que un nombre ajeno apuntado a 127.0.0.1 no llegue a la API desde el navegador.
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost", "testserver"])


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


class EmpresaNueva(BaseModel):
    nombre: str = Field(min_length=1, max_length=128)


@app.get("/empresas")
def empresas():
    with transaccion(USUARIOS) as usuarios:
        return empresas_db.listar(usuarios)


@app.post("/empresas", status_code=201)
def crear_empresa(nueva: EmpresaNueva):
    nombre = nueva.nombre.strip()
    if not nombre or not nombre.isprintable():
        raise HTTPException(422, "Nombre no válido")
    with transaccion(USUARIOS) as usuarios:
        if any(e["nombre"].lower() == nombre.lower() for e in empresas_db.listar(usuarios)):
            raise HTTPException(409, "Ya existe una empresa con ese nombre")
        empresa_id = empresas_db.crear(usuarios, nombre)
    return {"empresa_id": empresa_id, "nombre": nombre}


_LECTORES = {"text/csv": carga.leer_csv, "application/json": carga.leer_json}


def _cargar(empresa_id: uuid.UUID, leer, contenido: bytes, solo_revisar: bool) -> dict:
    try:
        lectura = leer(contenido)
    except carga.ArchivoInvalido as error:
        raise HTTPException(422, str(error)) from None
    with de_empresa(empresa_id) as (central, usuarios):
        if solo_revisar:
            return carga.revisar(usuarios, lectura)
        resultado = carga.guardar(usuarios, empresa_id, lectura)
        historial.registrar(central, usuarios, empresa_id)
        return resultado


@app.post("/empresas/{empresa_id}/carga")
async def cargar(empresa_id: uuid.UUID, pedido: Request, revisar: bool = False):
    """El archivo va como cuerpo del pedido, con Content-Type text/csv o application/json.

    Con ?revisar=true no guarda nada. Esos tipos además impiden que otra página web lo mande sin permiso del navegador.
    """
    leer = _LECTORES.get(pedido.headers.get("content-type", "").split(";")[0].strip().lower())
    if leer is None:
        raise HTTPException(415, "Content-Type tiene que ser text/csv o application/json")
    contenido = bytearray()
    async for parte in pedido.stream():
        contenido += parte
        if len(contenido) > carga.MAX_BYTES:
            raise HTTPException(413, "El archivo supera los 5 MB")
    return await run_in_threadpool(_cargar, empresa_id, leer, bytes(contenido), revisar)


@app.get("/fuentes")
def fuentes():
    with transaccion(CENTRAL) as central:
        return consultas.estado_fuentes(central)


@app.get("/empresas/{empresa_id}/historial")
def ver_historial(empresa_id: uuid.UUID):
    with de_empresa(empresa_id) as (central, usuarios):
        return historial.ver(central, usuarios, empresa_id)


@app.post("/empresas/{empresa_id}/fuentes/actualizar", status_code=202)
def actualizar_fuentes(empresa_id: uuid.UUID):
    """Deja el pedido; lo atiende la sincronización, que es la única que escribe fuentes."""
    with de_empresa(empresa_id) as (_, usuarios):
        usuarios.execute(text(
            "INSERT INTO cola_busquedas (empresa_id, cve_id) VALUES (:e, 'ACTUALIZAR') "
            "ON CONFLICT (empresa_id, cve_id) WHERE estado = 'pendiente' DO NOTHING"
        ), {"e": empresa_id})
    return {"pedido": True}


@app.get("/empresas/{empresa_id}/resumen")
def resumen(empresa_id: uuid.UUID):
    with de_empresa(empresa_id) as (central, usuarios):
        return consultas.resumen_empresa(central, usuarios)


@app.get("/empresas/{empresa_id}/programas/{programa_id}")
def programa(empresa_id: uuid.UUID, programa_id: uuid.UUID):
    with de_empresa(empresa_id) as (central, usuarios):
        return _o_404(consultas.estado_programa(central, usuarios, programa_id), "el programa")


@app.get("/empresas/{empresa_id}/equipos/{equipo_id}")
def equipo(empresa_id: uuid.UUID, equipo_id: uuid.UUID):
    with de_empresa(empresa_id) as (central, usuarios):
        return _o_404(consultas.estado_equipo(central, usuarios, equipo_id), "el equipo")


@app.get("/empresas/{empresa_id}/grupos")
def grupos(empresa_id: uuid.UUID):
    with de_empresa(empresa_id) as (_, usuarios):
        return [dict(f) for f in usuarios.execute(text(
            "SELECT grupo_id, g.nombre, count(equipo_id) AS equipos FROM grupos g "
            "LEFT JOIN equipos e USING (empresa_id, grupo_id) "
            "GROUP BY grupo_id, g.nombre ORDER BY g.nombre")).mappings()]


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
            "impacto": consultas.impacto_cve(central, usuarios, cve),
            "ficha": consultas.ficha_falla(central, cve)}


class ReportePedido(BaseModel):
    tipo: Literal["direccion", "peligros", "equipos"]
    grupo_id: uuid.UUID | None = None


@app.post("/empresas/{empresa_id}/reportes", status_code=201)
def crear_reporte(empresa_id: uuid.UUID, pedido: ReportePedido):
    with de_empresa(empresa_id) as (central, usuarios):
        datos = reportes.armar(central, usuarios, pedido.tipo, pedido.grupo_id,
                               datetime.now(timezone.utc))
        _o_404(datos, "el grupo")
        reporte_id = usuarios.execute(text(
            "INSERT INTO reportes (empresa_id, grupo_id, tipo, alcance, creado, datos, pdf) "
            "VALUES (:e, :g, :t, :a, :c, CAST(:d AS jsonb), :p) RETURNING reporte_id"
        ), {"e": empresa_id, "g": pedido.grupo_id, "t": pedido.tipo,
            "a": datos["grupo"] or "Toda la empresa", "c": datos["creado"],
            "d": json.dumps(datos, default=str),
            "p": reportes.a_pdf(reportes.a_html(datos))}).scalar_one()
    return {"reporte_id": reporte_id}


@app.get("/empresas/{empresa_id}/reportes")
def listar_reportes(empresa_id: uuid.UUID):
    with de_empresa(empresa_id) as (_, usuarios):
        return [dict(f) for f in usuarios.execute(text(
            "SELECT reporte_id, grupo_id, tipo, alcance, creado FROM reportes "
            "ORDER BY creado DESC LIMIT 100")).mappings()]


@app.get("/empresas/{empresa_id}/reportes/{reporte_id}.pdf")
def descargar_reporte(empresa_id: uuid.UUID, reporte_id: uuid.UUID, ver: bool = False):
    """El PDF guardado, byte por byte. Con ?ver=true se abre en el navegador."""
    with de_empresa(empresa_id) as (_, usuarios):
        fila = usuarios.execute(text(
            "SELECT tipo, creado, pdf FROM reportes WHERE reporte_id = :id"),
            {"id": reporte_id}).first()
    if fila is None:
        raise HTTPException(404, "No existe el reporte")
    modo = "inline" if ver else "attachment"
    nombre = f"argos-{fila.tipo}-{fila.creado.astimezone(reportes.ZONA):%Y-%m-%d-%H%M}.pdf"
    return Response(bytes(fila.pdf), media_type="application/pdf", headers={
        "Content-Disposition": f'{modo}; filename="{nombre}"', "X-Content-Type-Options": "nosniff",
        "Cache-Control": "private, no-store"})


SCRIPTS = {"linux": "argos-inventario.sh", "windows": "argos-inventario.ps1"}


@app.get("/scripts/{sistema}")
def script(sistema: Literal["linux", "windows"]):
    nombre = SCRIPTS[sistema]
    return FileResponse(Path(__file__).with_name("scripts") / nombre, filename=nombre,
                        media_type="text/plain; charset=utf-8",
                        headers={"X-Content-Type-Options": "nosniff"})


# La interfaz compilada. Va al final: las rutas de arriba tienen prioridad.
WEB = Path(__file__).resolve().parent.parent / "web"
if WEB.is_dir():
    app.mount("/", StaticFiles(directory=WEB, html=True), name="web")
