"""Crear cuenta: código al correo y, confirmado, elegir la clave.

La empresa y su administrador nacen recién al elegir la clave. No interviene nadie más.
"""
import hashlib
import logging
import secrets
import uuid

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import Connection, text

from app import correo, cuentas, empresas, frenos, sesiones
from app.db import USUARIOS, fijar_empresa
from app import idioma
from app.idioma import tr

publico = APIRouter()
log = logging.getLogger("argos")

MINUTOS_CODIGO, INTENTOS_CODIGO = 10, 5
MINUTOS_CLAVE = 30
PENDIENTES_MAXIMOS = 200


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
        raise HTTPException(415, tr("Content-Type tiene que ser application/json"))


def _abierto(pedido: Request) -> None:
    _solo_json(pedido)
    if not correo.configurado():
        raise HTTPException(503, tr("El registro no está disponible: falta configurar el correo"))


def _mandar(para: str, asunto: str, cuerpo: str) -> None:
    try:
        correo.enviar(para, asunto, cuerpo)
    except correo.NoSePudo:
        log.exception("Falló el envío de un correo")
        raise HTTPException(502, tr("No se pudo mandar el correo. Probá más tarde.")) from None


def _nombre_libre(usuarios: Connection, nombre: str) -> None:
    if any(e["nombre"].lower() == nombre.lower() for e in empresas.listar(usuarios)):
        raise HTTPException(409, tr("Ya hay una empresa con ese nombre. Si es la tuya, pedile la cuenta a su administrador; si no, usá otro nombre."))


@publico.get("/registro")
def registro():
    return {"disponible": correo.configurado(), "soporte": correo.soporte()}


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
        raise HTTPException(422, tr("Completá tu nombre y el de la empresa"))
    try:
        frenos.reservar("alta-ip", pedido.client.host if pedido.client else "?")
        frenos.reservar("alta-correo", direccion)
    except frenos.Frenado:
        raise HTTPException(429, tr("Demasiados pedidos. Probá de nuevo en 15 minutos.")) from None

    # Lo que escribió quien pide no va en este correo: la casilla todavía puede ser ajena.
    with _transaccion() as usuarios:
        _ver_solicitudes(usuarios)
        usuarios.execute(text("DELETE FROM solicitudes WHERE vence < now() OR correo = :c"),
                         {"c": direccion})
        _nombre_libre(usuarios, empresa)
        if _hay_cuenta(usuarios, direccion):
            _mandar(direccion, tr("Argos: ya tenés una cuenta"),
                    tr("Alguien quiso crear una cuenta en Argos con este correo, que ya tiene una.\nSi no fuiste vos, no hace falta que hagas nada."))
        else:
            if usuarios.execute(text(
                    "SELECT count(*) FROM solicitudes")).scalar_one() >= PENDIENTES_MAXIMOS:
                raise HTTPException(503, tr("No se pueden crear cuentas por ahora"))
            codigo = f"{secrets.randbelow(10**6):06d}"
            usuarios.execute(text(
                "INSERT INTO solicitudes (nombre, correo, empresa, codigo, vence) VALUES "
                "(:n, :c, :e, :k, now() + make_interval(mins => :m))"),
                {"n": nombre, "c": direccion, "e": empresa, "k": _resumen(codigo),
                 "m": MINUTOS_CODIGO})
            _mandar(direccion, tr("Argos: tu código de confirmación"),
                    tr("Tu código es {codigo}. Vale {minutos} minutos.\nSi no estás creando una cuenta en Argos, ignorá este correo.",
                       codigo=codigo, minutos=MINUTOS_CODIGO))
    return {"enviado": True}


class Codigo(BaseModel):
    correo: str = Field(max_length=256)
    codigo: str = Field(max_length=12)


@publico.post("/solicitudes/confirmar", dependencies=[Depends(_abierto)])
def confirmar(datos: Codigo):
    """Con el código correcto devuelve el comprobante para elegir la clave, en esta misma pantalla."""
    direccion, codigo = datos.correo.strip().lower(), datos.codigo.strip()
    # El intento se anota en su propia transacción, para que quede aunque falle.
    with _transaccion() as usuarios:
        _ver_solicitudes(usuarios)
        fila = usuarios.execute(text(
            "UPDATE solicitudes SET intentos = intentos + 1 WHERE correo = :c "
            "AND estado = 'sin_confirmar' AND vence > now() AND intentos < :t "
            "RETURNING solicitud_id, codigo"), {"c": direccion, "t": INTENTOS_CODIGO}).first()
    if fila is None or not secrets.compare_digest(fila.codigo, _resumen(codigo)):
        raise HTTPException(422, tr("El código no es correcto o venció. Pedí uno nuevo."))
    token = secrets.token_urlsafe(32)
    with _transaccion() as usuarios:
        _ver_solicitudes(usuarios)
        # "pendiente": correo confirmado, falta la clave. El código deja de servir.
        if not usuarios.execute(text(
                "UPDATE solicitudes SET estado = 'pendiente', codigo = :k, "
                "vence = now() + make_interval(mins => :m) "
                "WHERE solicitud_id = :i AND estado = 'sin_confirmar'"),
                {"k": _resumen(token), "m": MINUTOS_CLAVE, "i": fila.solicitud_id}).rowcount:
            raise HTTPException(422, tr("Ese código ya se usó"))
    return {"token": token}


class Clave(BaseModel):
    token: str = Field(max_length=128)
    clave: str = Field(max_length=cuentas.LARGO_MAXIMO)


@publico.post("/clave-nueva", dependencies=[Depends(_abierto)])
def crear_cuenta(datos: Clave, pedido: Request):
    """Crea la empresa con su administrador y deja la sesión abierta.

    Nunca suma a alguien a una empresa que ya existe.
    """
    with _transaccion() as usuarios:
        _ver_solicitudes(usuarios)
        s = usuarios.execute(text(
            "DELETE FROM solicitudes WHERE codigo = :k AND estado = 'pendiente' AND vence > now() "
            "RETURNING empresa_id, nombre, correo, empresa"), {"k": _resumen(datos.token)}).first()
        if s is None:
            raise HTTPException(422, tr("Pasó demasiado tiempo. Empezá de nuevo."))
        # Dos altas a la vez con el mismo nombre: la segunda espera y ve la primera.
        usuarios.execute(text("SELECT pg_advisory_xact_lock(hashtext(lower(:n)))"),
                         {"n": s.empresa})
        _nombre_libre(usuarios, s.empresa)
        fijar_empresa(usuarios, s.empresa_id)
        usuarios.execute(text("INSERT INTO empresas (empresa_id, nombre) VALUES (:e, :n)"),
                         {"e": s.empresa_id, "n": s.empresa})
        try:
            cuenta_id = cuentas.crear(usuarios, s.empresa_id, s.correo, s.nombre, datos.clave,
                                      "administrador")
            usuarios.execute(text("UPDATE cuentas SET idioma = :l WHERE cuenta_id = :i"),
                             {"l": idioma.actual(), "i": cuenta_id})
        except cuentas.Invalido as error:
            raise HTTPException(422, str(error)) from None   # la transacción se deshace entera
        usuarios.execute(text("UPDATE cuentas SET ultimo_acceso = now() WHERE cuenta_id = :i"),
                         {"i": cuenta_id})
    sesiones.abrir(pedido, cuenta_id, s.empresa_id, 1)
    return sesiones.quien(sesiones.actual_sin_comprobante(pedido), pedido)
