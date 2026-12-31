"""Pedir acceso: código al correo, revisión de una persona y enlace para elegir la clave.

Pedir no crea ninguna cuenta. La empresa y su administrador nacen recién al aprobar.
"""
import hashlib
import logging
import secrets
import uuid

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import Connection, text

from app import correo, cuentas, empresas
from app.db import USUARIOS, fijar_empresa
from app.sesiones import Sesion, actual

publico = APIRouter()
revision = APIRouter()
log = logging.getLogger("argos")

MINUTOS_CODIGO, INTENTOS_CODIGO = 10, 5
HORAS_ENLACE = 72
PENDIENTES_MAXIMOS = 200
_por_ip: dict[str, list[float]] = {}
_por_correo: dict[str, list[float]] = {}


def _resumen(secreto: str) -> str:
    return hashlib.sha256(secreto.encode()).hexdigest()


def _transaccion():
    from app import main   # las pruebas reemplazan main.transaccion
    return main.transaccion(USUARIOS)


def _ver_solicitudes(usuarios: Connection) -> None:
    usuarios.execute(text("SELECT set_config('app.solicitudes', 'si', true)"))


def _hay_cuenta(usuarios: Connection, direccion: str) -> bool:
    usuarios.execute(text("SELECT set_config('app.correo', :c, true)"), {"c": direccion})
    return usuarios.execute(text("SELECT 1 FROM cuentas WHERE correo = :c"),
                            {"c": direccion}).first() is not None


def _solo_json(pedido: Request) -> None:
    # Exigir JSON impide que otra página mande el formulario sin permiso del navegador.
    if pedido.headers.get("content-type", "").split(";")[0].strip() != "application/json":
        raise HTTPException(415, "Content-Type tiene que ser application/json")


def _abierto(pedido: Request) -> None:
    _solo_json(pedido)
    if not correo.configurado():
        raise HTTPException(503, "El registro no está disponible: falta configurar el correo")


def _mandar(para: str, asunto: str, cuerpo: str) -> None:
    try:
        correo.enviar(para, asunto, cuerpo)
    except correo.NoSePudo:
        log.exception("Falló el envío de un correo")
        raise HTTPException(502, "No se pudo mandar el correo. Probá más tarde.") from None


@publico.get("/registro")
def registro():
    return {"disponible": correo.configurado()}


class Pedido(BaseModel):
    nombre: str = Field(max_length=100)
    correo: str = Field(max_length=256)
    empresa: str = Field(max_length=100)


@publico.post("/solicitudes", status_code=202, dependencies=[Depends(_abierto)])
def solicitar(datos: Pedido, pedido: Request):
    """Responde igual exista o no una cuenta con ese correo."""
    nombre, empresa = datos.nombre.strip(), datos.empresa.strip()
    try:
        direccion = cuentas.normalizar(datos.correo)
    except cuentas.Invalido as error:
        raise HTTPException(422, str(error)) from None
    if not all(v and v.isprintable() for v in (nombre, empresa)):
        raise HTTPException(422, "Completá tu nombre y el de la empresa")
    try:
        cuentas.reservar(pedido.client.host if pedido.client else "?", almacen=_por_ip)
        cuentas.reservar(direccion, almacen=_por_correo)
    except cuentas.Frenado:
        raise HTTPException(429, "Demasiados pedidos. Probá de nuevo en 15 minutos.") from None

    # Lo que escribió quien pide no va en este correo: la casilla todavía puede ser ajena.
    with _transaccion() as usuarios:
        _ver_solicitudes(usuarios)
        usuarios.execute(text(
            "DELETE FROM solicitudes WHERE estado = 'sin_confirmar' "
            "AND (vence < now() OR correo = :c)"), {"c": direccion})
        if _hay_cuenta(usuarios, direccion):
            _mandar(direccion, "Argos: ya tenés una cuenta",
                    "Alguien pidió acceso a Argos con este correo, que ya tiene una cuenta.\n"
                    "Si no fuiste vos, no hace falta que hagas nada.")
        elif usuarios.execute(text("SELECT 1 FROM solicitudes WHERE correo = :c "
                                   "AND estado = 'pendiente'"), {"c": direccion}).first():
            _mandar(direccion, "Argos: tu solicitud está en revisión",
                    "Ya tenemos tu solicitud. Te avisamos cuando se revise.")
        else:
            if usuarios.execute(text(
                    "SELECT count(*) FROM solicitudes WHERE estado IN "
                    "('sin_confirmar', 'pendiente')")).scalar_one() >= PENDIENTES_MAXIMOS:
                raise HTTPException(503, "No se reciben solicitudes por ahora")
            codigo = f"{secrets.randbelow(10**6):06d}"
            usuarios.execute(text(
                "INSERT INTO solicitudes (nombre, correo, empresa, codigo, vence) VALUES "
                "(:n, :c, :e, :k, now() + make_interval(mins => :m))"),
                {"n": nombre, "c": direccion, "e": empresa, "k": _resumen(codigo),
                 "m": MINUTOS_CODIGO})
            _mandar(direccion, "Argos: tu código de confirmación",
                    f"Tu código es {codigo}. Vale {MINUTOS_CODIGO} minutos.\n"
                    "Si no pediste acceso a Argos, ignorá este correo.")
    return {"enviado": True}


class Codigo(BaseModel):
    correo: str = Field(max_length=256)
    codigo: str = Field(max_length=12)


@publico.post("/solicitudes/confirmar", dependencies=[Depends(_abierto)])
def confirmar(datos: Codigo):
    direccion, codigo = datos.correo.strip().lower(), datos.codigo.strip()
    # El intento se anota en su propia transacción, para que quede aunque falle.
    with _transaccion() as usuarios:
        _ver_solicitudes(usuarios)
        fila = usuarios.execute(text(
            "UPDATE solicitudes SET intentos = intentos + 1 WHERE correo = :c "
            "AND estado = 'sin_confirmar' AND vence > now() AND intentos < :t "
            "RETURNING solicitud_id, codigo"), {"c": direccion, "t": INTENTOS_CODIGO}).first()
    if fila is None or not secrets.compare_digest(fila.codigo, _resumen(codigo)):
        raise HTTPException(422, "El código no es correcto o venció. Pedí uno nuevo.")
    with _transaccion() as usuarios:
        _ver_solicitudes(usuarios)
        s = usuarios.execute(text(
            "UPDATE solicitudes SET estado = 'pendiente' WHERE solicitud_id = :i "
            "AND estado = 'sin_confirmar' RETURNING nombre, correo, empresa"),
            {"i": fila.solicitud_id}).first()
        if s is not None:
            _mandar(correo.revision(), "Argos: nueva solicitud de acceso",
                    f"Nombre: {s.nombre}\nCorreo (confirmado): {s.correo}\n"
                    f"Empresa: {s.empresa}\n\nRevisala entrando con tu cuenta:\n"
                    f"{correo.direccion('solicitudes')}")
    return {"confirmado": True}


class Clave(BaseModel):
    token: str = Field(max_length=128)
    clave: str = Field(max_length=cuentas.LARGO_MAXIMO)


_VENCIDO = "El enlace no sirve: ya se usó o venció."


@publico.post("/clave-nueva", dependencies=[Depends(_solo_json)])
def elegir_clave(datos: Clave, pedido: Request):
    """El enlace es `empresa.secreto` y sirve una sola vez."""
    empresa, _, secreto = datos.token.partition(".")
    try:
        empresa_id = uuid.UUID(empresa)
    except ValueError:
        raise HTTPException(422, _VENCIDO) from None
    with _transaccion() as usuarios:
        fijar_empresa(usuarios, empresa_id)
        cuenta_id = usuarios.execute(text(
            "DELETE FROM enlaces WHERE resumen = :r AND vence > now() RETURNING cuenta_id"),
            {"r": _resumen(secreto)}).scalar()
        if cuenta_id is None:
            raise HTTPException(422, _VENCIDO)
        try:
            cuentas.cambiar_clave(usuarios, cuenta_id, datos.clave)
        except cuentas.Invalido as error:
            raise HTTPException(422, str(error)) from None   # el enlace no se gasta
    # Si en este navegador había otra cuenta abierta, se cierra: no hay que caer en su panel.
    pedido.session.clear()
    return {"listo": True}


def revisor(sesion: Sesion = Depends(actual)) -> Sesion:
    if not sesion.revisor:
        raise HTTPException(403, "Solo quien revisa las solicitudes puede hacer esto")
    return sesion


def _mandar_enlace(usuarios: Connection, empresa_id, cuenta_id, direccion: str) -> None:
    """`usuarios` tiene que venir con la empresa ya fijada. Anula los enlaces anteriores."""
    secreto = secrets.token_urlsafe(32)
    usuarios.execute(text("DELETE FROM enlaces WHERE cuenta_id = :c"), {"c": cuenta_id})
    usuarios.execute(text(
        "INSERT INTO enlaces (resumen, empresa_id, cuenta_id, vence) VALUES "
        "(:r, :e, :c, now() + make_interval(hours => :h))"),
        {"r": _resumen(secreto), "e": empresa_id, "c": cuenta_id, "h": HORAS_ENLACE})
    _mandar(direccion, "Argos: elegí tu clave",
            f"Tu solicitud fue aprobada. Elegí tu clave acá (vale {HORAS_ENLACE} horas, "
            f"una sola vez):\n{correo.direccion(f'clave-nueva/{empresa_id}.{secreto}')}")


def _solicitud(usuarios: Connection, solicitud_id: uuid.UUID, estado: str):
    _ver_solicitudes(usuarios)
    s = usuarios.execute(text(
        "SELECT solicitud_id, empresa_id, nombre, correo, empresa FROM solicitudes "
        "WHERE solicitud_id = :i AND estado = :s FOR UPDATE"),
        {"i": solicitud_id, "s": estado}).first()
    if s is None:
        raise HTTPException(404, "No hay una solicitud así para resolver")
    return s


@revision.get("/solicitudes", dependencies=[Depends(revisor)])
def listar():
    with _transaccion() as usuarios:
        _ver_solicitudes(usuarios)
        nombres = {e["nombre"].lower() for e in empresas.listar(usuarios)}
        return [dict(f) | {"empresa_existe": f["estado"] == "pendiente"
                           and f["empresa"].lower() in nombres}
                for f in usuarios.execute(text(
                    "SELECT solicitud_id, nombre, correo, empresa, estado, creada, resuelta "
                    "FROM solicitudes WHERE estado <> 'sin_confirmar' "
                    "ORDER BY (estado = 'pendiente') DESC, creada DESC LIMIT 200")).mappings()]


@revision.post("/solicitudes/{solicitud_id}/aprobar", dependencies=[Depends(revisor)])
def aprobar(solicitud_id: uuid.UUID):
    """Crea una empresa nueva y su administrador. Nunca suma a alguien a una que ya existe."""
    if not correo.configurado():
        raise HTTPException(503, "Falta configurar el correo")
    with _transaccion() as usuarios:
        s = _solicitud(usuarios, solicitud_id, "pendiente")
        if any(e["nombre"].lower() == s.empresa.lower() for e in empresas.listar(usuarios)):
            raise HTTPException(409, "Ya hay una empresa con ese nombre: rechazala y que "
                                     "pida de nuevo con otro, o que la invite su administrador")
        fijar_empresa(usuarios, s.empresa_id)
        usuarios.execute(text("INSERT INTO empresas (empresa_id, nombre) VALUES (:e, :n)"),
                         {"e": s.empresa_id, "n": s.empresa})
        try:
            cuenta_id = cuentas.crear(usuarios, s.empresa_id, s.correo, s.nombre,
                                      secrets.token_urlsafe(32), "administrador")
        except cuentas.Invalido as error:
            raise HTTPException(409, str(error)) from None
        usuarios.execute(text("UPDATE solicitudes SET estado = 'aprobada', resuelta = now() "
                              "WHERE solicitud_id = :i"), {"i": solicitud_id})
        _mandar_enlace(usuarios, s.empresa_id, cuenta_id, s.correo)
    return {"estado": "aprobada"}


@revision.post("/solicitudes/{solicitud_id}/rechazar", dependencies=[Depends(revisor)])
def rechazar(solicitud_id: uuid.UUID):
    with _transaccion() as usuarios:
        _solicitud(usuarios, solicitud_id, "pendiente")
        usuarios.execute(text("UPDATE solicitudes SET estado = 'rechazada', resuelta = now() "
                              "WHERE solicitud_id = :i"), {"i": solicitud_id})
    return {"estado": "rechazada"}


@revision.post("/solicitudes/{solicitud_id}/enlace", dependencies=[Depends(revisor)])
def reenviar(solicitud_id: uuid.UUID):
    """Para quien fue aprobado y dejó vencer el enlace. No sirve si ya entró alguna vez."""
    if not correo.configurado():
        raise HTTPException(503, "Falta configurar el correo")
    with _transaccion() as usuarios:
        s = _solicitud(usuarios, solicitud_id, "aprobada")
        fijar_empresa(usuarios, s.empresa_id)
        cuenta_id = usuarios.execute(text(
            "SELECT cuenta_id FROM cuentas WHERE empresa_id = :e AND correo = :c "
            "AND activa AND ultimo_acceso IS NULL"), {"e": s.empresa_id, "c": s.correo}).scalar()
        if cuenta_id is None:
            raise HTTPException(409, "Esa persona ya entró: no corresponde mandar otro enlace")
        _mandar_enlace(usuarios, s.empresa_id, cuenta_id, s.correo)
    return {"enviado": True}
