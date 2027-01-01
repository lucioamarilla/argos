import json
import logging
import os
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from functools import cache
from pathlib import Path
from typing import Literal

from fastapi import APIRouter, Depends, FastAPI, HTTPException, Request, Response
from fastapi.concurrency import run_in_threadpool
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from sqlalchemy import text
from starlette.middleware.sessions import SessionMiddleware

from app import actividad, carga, codigos, consultas, historial, reportes, sesiones, solicitudes
from app.cabeceras import CabecerasDeSeguridad
from app.cuerpo import TopeDeCuerpo
from app.busqueda import buscar
from app.db import CENTRAL, USUARIOS, fijar_empresa, motor
from app.lectores import es_cve
from app.sesiones import Sesion, actual, administrador
from app.idioma import IdiomaDelPedido, N_, tr

# Sin documentación interactiva: sería una ruta más abierta sin sesión.
app = FastAPI(title="Argos", docs_url=None, redoc_url=None, openapi_url=None)
log = logging.getLogger("argos")
app.add_middleware(
    SessionMiddleware, secret_key=codigos.SECRETO,
    session_cookie="argos", max_age=12 * 3600, same_site="strict",
    https_only=os.environ.get("ARGOS_COOKIE_SEGURA") == "1")
app.add_middleware(TopeDeCuerpo)
app.add_middleware(IdiomaDelPedido)
# Que un nombre ajeno apuntado a 127.0.0.1 no llegue a la API desde el navegador.
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost", "testserver"])
# El último agregado es el más externo: alcanza también a lo que cortan los de arriba.
app.add_middleware(CabecerasDeSeguridad)


@cache
def motor_api(base: str):
    return motor(base, "api")


@contextmanager
def transaccion(base: str):
    with motor_api(base).begin() as conexion:
        yield conexion


@contextmanager
def de_empresa(empresa_id: uuid.UUID):
    """(central, usuarios) limitada a la empresa de la sesión."""
    with transaccion(CENTRAL) as central, transaccion(USUARIOS) as usuarios:
        fijar_empresa(usuarios, empresa_id)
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
        raise HTTPException(404, tr(que))
    return ficha


# Todo lo que cuelga de acá exige sesión. Afuera quedan /salud, entrar, crear cuenta
# y la interfaz.
api = APIRouter(dependencies=[Depends(actual)])


_LECTORES = {"text/csv": carga.leer_csv, "application/json": carga.leer_json}


def _cargar(empresa_id: uuid.UUID, quien: str, leer, contenido: bytes, solo_revisar: bool) -> dict:
    try:
        lectura = leer(contenido)
    except carga.ArchivoInvalido as error:
        raise HTTPException(422, str(error)) from None
    try:
        with de_empresa(empresa_id) as (central, usuarios):
            if solo_revisar:
                return carga.revisar(usuarios, lectura)
            resultado = carga.guardar(usuarios, empresa_id, lectura)
            actividad.anotar(usuarios, empresa_id, quien, N_("Cargó equipos"),
                             f"{resultado['equipos_creados']} nuevos, "
                             f"{resultado['equipos_actualizados']} actualizados")
            historial.registrar(central, usuarios, empresa_id)
            return resultado
    except carga.ArchivoInvalido as error:
        raise HTTPException(422, str(error)) from None


@api.post("/carga")
async def cargar(pedido: Request, revisar: bool = False,
                 sesion: Sesion = Depends(administrador)):
    """El archivo va como cuerpo del pedido, con Content-Type text/csv o application/json.

    Con ?revisar=true no guarda nada. Esos tipos además impiden que otra página web lo mande sin permiso del navegador.
    """
    leer = _LECTORES.get(pedido.headers.get("content-type", "").split(";")[0].strip().lower())
    if leer is None:
        raise HTTPException(415, tr("Content-Type tiene que ser text/csv o application/json"))
    contenido = bytearray()
    async for parte in pedido.stream():
        contenido += parte
        if len(contenido) > carga.MAX_BYTES:
            raise HTTPException(413, tr("El archivo supera los 5 MB"))
    return await run_in_threadpool(_cargar, sesion.empresa_id, sesion.correo, leer, bytes(contenido), revisar)


@api.get("/fuentes")
def fuentes():
    with transaccion(CENTRAL) as central:
        return consultas.estado_fuentes(central)


@api.get("/historial")
def ver_historial(sesion: Sesion = Depends(actual)):
    with de_empresa(sesion.empresa_id) as (central, usuarios):
        return historial.ver(central, usuarios, sesion.empresa_id)


@api.post("/fuentes/actualizar", status_code=202)
def actualizar_fuentes(sesion: Sesion = Depends(administrador)):
    """Deja el pedido; lo atiende la sincronización, que es la única que escribe fuentes."""
    with de_empresa(sesion.empresa_id) as (_, usuarios):
        usuarios.execute(text(
            "INSERT INTO cola_busquedas (empresa_id, cve_id) VALUES (:e, 'ACTUALIZAR') "
            "ON CONFLICT (empresa_id, cve_id) WHERE estado = 'pendiente' DO NOTHING"
        ), {"e": sesion.empresa_id})
        actividad.anotar(usuarios, sesion.empresa_id, sesion.correo, N_("Pidió actualizar las fuentes"))
    return {"pedido": True}


@api.get("/resumen")
def resumen(sesion: Sesion = Depends(actual)):
    with de_empresa(sesion.empresa_id) as (central, usuarios):
        return consultas.resumen_empresa(central, usuarios)


@api.get("/programas/{programa_id}")
def programa(programa_id: uuid.UUID, sesion: Sesion = Depends(actual)):
    with de_empresa(sesion.empresa_id) as (central, usuarios):
        return _o_404(consultas.estado_programa(central, usuarios, programa_id), N_("No existe el programa"))


@api.get("/equipos/{equipo_id}")
def equipo(equipo_id: uuid.UUID, sesion: Sesion = Depends(actual)):
    with de_empresa(sesion.empresa_id) as (central, usuarios):
        return _o_404(consultas.estado_equipo(central, usuarios, equipo_id), N_("No existe el equipo"))


class NombreDeEquipo(BaseModel):
    nombre: str = Field(max_length=128)


@api.patch("/equipos/{equipo_id}")
def renombrar_equipo(equipo_id: uuid.UUID, datos: NombreDeEquipo,
                     sesion: Sesion = Depends(administrador)):
    """El nombre elegido se respeta aunque el próximo inventario traiga otro."""
    nombre = datos.nombre.strip()
    if not nombre or not nombre.isprintable():
        raise HTTPException(422, tr("Falta el nombre o no es válido"))
    with de_empresa(sesion.empresa_id) as (central, usuarios):
        anterior = usuarios.execute(text(
            "SELECT nombre FROM equipos WHERE equipo_id = :i FOR UPDATE"), {"i": equipo_id}).scalar()
        _o_404(None if anterior is None else {}, N_("No existe el equipo"))
        usuarios.execute(text(
            "UPDATE equipos SET nombre = :n, renombrado = true WHERE equipo_id = :i"),
            {"n": nombre, "i": equipo_id})
        actividad.anotar(usuarios, sesion.empresa_id, sesion.correo, N_("Renombró un equipo"),
                         f"{anterior} → {nombre}")
        historial.registrar(central, usuarios, sesion.empresa_id)
    return {"nombre": nombre}


@api.delete("/equipos/{equipo_id}", status_code=204)
def borrar_equipo(equipo_id: uuid.UUID, sesion: Sesion = Depends(administrador)):
    """Borra el equipo y su inventario. Los reportes ya guardados no cambian."""
    with de_empresa(sesion.empresa_id) as (central, usuarios):
        nombre = usuarios.execute(text(
            "DELETE FROM equipos WHERE equipo_id = :i RETURNING nombre"), {"i": equipo_id}).scalar()
        _o_404(None if nombre is None else {}, N_("No existe el equipo"))
        actividad.anotar(usuarios, sesion.empresa_id, sesion.correo, N_("Borró un equipo"), nombre)
        historial.registrar(central, usuarios, sesion.empresa_id)


@api.get("/actividad")
def ver_actividad(sesion: Sesion = Depends(administrador)):
    with de_empresa(sesion.empresa_id) as (_, usuarios):
        return actividad.ver(usuarios)


@api.get("/grupos")
def grupos(sesion: Sesion = Depends(actual)):
    with de_empresa(sesion.empresa_id) as (_, usuarios):
        return [dict(f) for f in usuarios.execute(text(
            "SELECT grupo_id, g.nombre, count(equipo_id) AS equipos FROM grupos g "
            "LEFT JOIN equipos e USING (empresa_id, grupo_id) "
            "GROUP BY grupo_id, g.nombre ORDER BY g.nombre")).mappings()]


@api.get("/grupos/{grupo_id}")
def grupo(grupo_id: uuid.UUID, sesion: Sesion = Depends(actual)):
    with de_empresa(sesion.empresa_id) as (central, usuarios):
        return _o_404(consultas.resumen_grupo(central, usuarios, grupo_id), N_("No existe el grupo"))


@api.get("/cve/{cve}")
def cve(cve: str, sesion: Sesion = Depends(actual)):
    """Datos del CVE (si faltan, los pide a la sincronización) y a qué PC afecta."""
    cve = cve.strip().upper()
    if not es_cve(cve):
        raise HTTPException(422, tr("No es un identificador CVE válido"))
    with de_empresa(sesion.empresa_id) as (central, usuarios):
        return buscar(central, usuarios, sesion.empresa_id, cve) | {
            "impacto": consultas.impacto_cve(central, usuarios, cve),
            "ficha": consultas.ficha_falla(central, cve)}


class ReportePedido(BaseModel):
    tipo: Literal["direccion", "peligros", "equipos"]
    grupo_id: uuid.UUID | None = None


@api.post("/reportes", status_code=201)
def crear_reporte(pedido: ReportePedido, sesion: Sesion = Depends(actual)):
    with de_empresa(sesion.empresa_id) as (central, usuarios):
        datos = reportes.armar(central, usuarios, pedido.tipo, pedido.grupo_id,
                               datetime.now(timezone.utc))
        _o_404(datos, N_("No existe el grupo"))
        reporte_id = usuarios.execute(text(
            "INSERT INTO reportes (empresa_id, grupo_id, tipo, alcance, creado, datos, pdf) "
            "VALUES (:e, :g, :t, :a, :c, CAST(:d AS jsonb), :p) RETURNING reporte_id"
        ), {"e": sesion.empresa_id, "g": pedido.grupo_id, "t": pedido.tipo,
            "a": datos["grupo"] or tr("Toda la empresa"), "c": datos["creado"],
            "d": json.dumps(datos, default=str),
            "p": reportes.a_pdf(reportes.a_html(datos))}).scalar_one()
    return {"reporte_id": reporte_id}


@api.get("/reportes")
def listar_reportes(sesion: Sesion = Depends(actual)):
    with de_empresa(sesion.empresa_id) as (_, usuarios):
        return [dict(f) for f in usuarios.execute(text(
            "SELECT reporte_id, grupo_id, tipo, alcance, creado FROM reportes "
            "ORDER BY creado DESC LIMIT 100")).mappings()]


@api.get("/reportes/{reporte_id}.pdf")
def descargar_reporte(reporte_id: uuid.UUID, ver: bool = False,
                      sesion: Sesion = Depends(actual)):
    """El PDF guardado, byte por byte. Con ?ver=true se abre en el navegador."""
    with de_empresa(sesion.empresa_id) as (_, usuarios):
        fila = usuarios.execute(text(
            "SELECT tipo, creado, pdf FROM reportes WHERE reporte_id = :id"),
            {"id": reporte_id}).first()
    if fila is None:
        raise HTTPException(404, tr("No existe el reporte"))
    modo = "inline" if ver else "attachment"
    nombre = f"argos-{fila.tipo}-{fila.creado.astimezone(reportes.ZONA):%Y-%m-%d-%H%M}.pdf"
    return Response(bytes(fila.pdf), media_type="application/pdf", headers={
        "Content-Disposition": f'{modo}; filename="{nombre}"', "X-Content-Type-Options": "nosniff",
        "Cache-Control": "private, no-store"})


SCRIPTS = {"linux": "argos-inventario.sh", "windows": "argos-inventario.ps1"}


@api.get("/scripts/{sistema}")
def script(sistema: Literal["linux", "windows"]):
    nombre = SCRIPTS[sistema]
    return FileResponse(Path(__file__).with_name("scripts") / nombre, filename=nombre,
                        media_type="text/plain; charset=utf-8",
                        headers={"X-Content-Type-Options": "nosniff"})


app.include_router(sesiones.router)
app.include_router(solicitudes.publico)
app.include_router(api)

# La interfaz compilada. Va al final: las rutas de arriba tienen prioridad.
WEB = Path(__file__).resolve().parent.parent / "web"
if WEB.is_dir():
    app.mount("/", StaticFiles(directory=WEB, html=True), name="web")
