"""Entrar, salir, quién soy y administración de cuentas.

La sesión es la cookie firmada de Starlette (HttpOnly, SameSite=Strict). En cada pedido se
vuelve a mirar la cuenta: desactivarla, cambiarle la clave o salir invalida la cookie.
La empresa sale siempre de acá, nunca de un dato del navegador.
"""
import logging
import secrets
import uuid
from dataclasses import dataclass
from typing import Literal

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from app import actividad, codigos, correo, cuentas, frenos
from app.db import USUARIOS, fijar_empresa
from app.idioma import N_, tr

router = APIRouter()
_FRENADO = N_("Demasiados intentos. Probá de nuevo en 15 minutos.")
_LIBRES_CON_CLAVE_PROVISORIA = ("/sesion", "/sesion/clave", "/sesion/idioma")
log = logging.getLogger("argos")


@dataclass
class Sesion:
    cuenta_id: uuid.UUID
    empresa_id: uuid.UUID
    empresa: str
    correo: str
    nombre: str
    rol: str
    debe_cambiar: bool
    idioma: str = "es"


def _transaccion():
    from app import main   # las pruebas reemplazan main.transaccion
    return main.transaccion(USUARIOS)


def actual(pedido: Request) -> Sesion:
    """La sesión del pedido. 401 si no hay; 403 si falta el comprobante contra CSRF."""
    datos = pedido.session
    try:
        cuenta_id, empresa_id = uuid.UUID(datos["u"]), uuid.UUID(datos["e"])
        version, csrf = int(datos["v"]), str(datos["csrf"])
    except (KeyError, ValueError, TypeError):
        raise HTTPException(401, tr("Hay que entrar")) from None
    if pedido.method not in ("GET", "HEAD") and not secrets.compare_digest(
            pedido.headers.get("x-csrf-token", "").encode(), csrf.encode()):
        raise HTTPException(403, tr("Falta el comprobante de la sesión: recargá la página"))
    with _transaccion() as usuarios:
        fijar_empresa(usuarios, empresa_id)
        c = usuarios.execute(text(
            "SELECT c.correo, c.nombre, c.rol, c.debe_cambiar, c.idioma, e.nombre AS empresa FROM cuentas c "
            "JOIN empresas e USING (empresa_id) "
            "WHERE c.cuenta_id = :i AND c.activa AND c.version = :v"
        ), {"i": cuenta_id, "v": version}).first()
    if c is None:
        pedido.session.clear()
        raise HTTPException(401, tr("Hay que entrar de nuevo"))
    if c.debe_cambiar and pedido.url.path not in _LIBRES_CON_CLAVE_PROVISORIA:
        raise HTTPException(403, tr("Primero cambiá la clave provisoria"))
    return Sesion(cuenta_id, empresa_id, c.empresa, c.correo, c.nombre, c.rol, c.debe_cambiar, c.idioma)


def administrador(sesion: Sesion = Depends(actual)) -> Sesion:
    if sesion.rol != "administrador":
        raise HTTPException(403, tr("Solo un administrador puede hacer esto"))
    return sesion


def abrir(pedido: Request, cuenta_id, empresa_id, version: int) -> None:
    pedido.session.clear()
    pedido.session.update(u=str(cuenta_id), e=str(empresa_id), v=version,
                          csrf=secrets.token_urlsafe(32))


def quien(sesion: Sesion, pedido: Request) -> dict:
    return {"empresa": sesion.empresa, "correo": sesion.correo, "nombre": sesion.nombre,
            "rol": sesion.rol, "debe_cambiar": sesion.debe_cambiar, "idioma": sesion.idioma,
            "csrf": pedido.session["csrf"]}


def _solo_json(pedido: Request) -> None:
    # Exigir JSON impide que otra página mande el formulario sin permiso del navegador.
    if pedido.headers.get("content-type", "").split(";")[0].strip() != "application/json":
        raise HTTPException(415, tr("Content-Type tiene que ser application/json"))


class Entrada(BaseModel):
    correo: str = Field(max_length=256)
    clave: str = Field(max_length=cuentas.LARGO_MAXIMO)
    codigo: str = Field(default="", max_length=12)


def _clave_guardada(usuarios, cuenta_id) -> str:
    return usuarios.execute(text("SELECT clave FROM cuentas WHERE cuenta_id = :i"),
                            {"i": cuenta_id}).scalar_one()


def _ingresar(pedido: Request, respuesta: Response, empresa_id, cuenta_id, version: int) -> dict:
    """Abre la sesión y recuerda el navegador."""
    with _transaccion() as usuarios:
        fijar_empresa(usuarios, empresa_id)
        usuarios.execute(text("UPDATE cuentas SET ultimo_acceso = now() WHERE cuenta_id = :i"),
                         {"i": cuenta_id})
        codigos.confiar(respuesta, cuenta_id, _clave_guardada(usuarios, cuenta_id))
    abrir(pedido, cuenta_id, empresa_id, version)
    return quien(actual_sin_comprobante(pedido), pedido)


@router.post("/sesion", dependencies=[Depends(_solo_json)])
def entrar(entrada: Entrada, pedido: Request, respuesta: Response):
    """Desde un navegador nuevo pide además un código, si hay correo configurado."""
    direccion = entrada.correo.strip().lower()
    try:
        with _transaccion() as usuarios:
            cuenta = cuentas.entrar(usuarios, direccion, entrada.clave)
    except cuentas.Frenado:
        raise HTTPException(429, tr(_FRENADO)) from None
    if cuenta is None:
        raise HTTPException(401, tr("El correo o la clave no son correctos"))
    if correo.configurado() and not codigos.es_confiable(pedido, cuenta.cuenta_id, cuenta.clave):
        if not entrada.codigo:
            with _transaccion() as usuarios:
                fijar_empresa(usuarios, cuenta.empresa_id)
                codigos.emitir(usuarios, cuenta.empresa_id, cuenta.cuenta_id, "entrar", direccion)
            return {"codigo_requerido": True}
        codigos.verificar(cuenta.empresa_id, cuenta.cuenta_id, "entrar", entrada.codigo)
    return _ingresar(pedido, respuesta, cuenta.empresa_id, cuenta.cuenta_id, cuenta.version)


class Olvido(BaseModel):
    correo: str = Field(max_length=256)


def _buscar(usuarios, direccion: str):
    usuarios.execute(text("SELECT set_config('app.correo', :c, true)"), {"c": direccion})
    cuenta = usuarios.execute(text(
        "SELECT cuenta_id, empresa_id FROM cuentas WHERE correo = :c AND activa"),
        {"c": direccion}).first()
    if cuenta:
        fijar_empresa(usuarios, cuenta.empresa_id)
    return cuenta


def _mandar_recuperacion(direccion: str) -> None:
    try:
        with _transaccion() as usuarios:
            if cuenta := _buscar(usuarios, direccion):
                codigos.emitir(usuarios, cuenta.empresa_id, cuenta.cuenta_id, "recuperar", direccion)
    except HTTPException as error:
        log.warning("No se mandó un código de recuperación: %s", error.detail)


def _con_correo(pedido: Request) -> None:
    _solo_json(pedido)
    if not correo.configurado():
        raise HTTPException(503, tr("No disponible: falta configurar el correo. Pedile al administrador que restablezca tu clave."))


@router.post("/recuperar", status_code=202, dependencies=[Depends(_con_correo)])
def olvide(datos: Olvido, pedido: Request, despues: BackgroundTasks):
    """Responde igual, y en el mismo tiempo, exista o no la cuenta."""
    direccion = datos.correo.strip().lower()
    try:
        frenos.reservar("recuperar-ip", pedido.client.host if pedido.client else "?")
        frenos.reservar("recuperar-correo", direccion)
    except frenos.Frenado:
        raise HTTPException(429, tr(_FRENADO)) from None
    despues.add_task(_mandar_recuperacion, direccion)
    return {"enviado": True}


class Recuperacion(BaseModel):
    correo: str = Field(max_length=256)
    codigo: str = Field(max_length=12)
    nueva: str = Field(max_length=cuentas.LARGO_MAXIMO)


@router.post("/recuperar/confirmar", dependencies=[Depends(_con_correo)])
def recuperar(datos: Recuperacion, pedido: Request, respuesta: Response):
    direccion = datos.correo.strip().lower()
    try:
        cuentas.validar_clave(datos.nueva)   # antes de gastar el código
    except cuentas.Invalido as error:
        raise HTTPException(422, str(error)) from None
    with _transaccion() as usuarios:
        cuenta = _buscar(usuarios, direccion)
    if cuenta is None:
        raise HTTPException(422, tr("El código no es correcto o venció."))
    codigos.verificar(cuenta.empresa_id, cuenta.cuenta_id, "recuperar", datos.codigo)
    with _transaccion() as usuarios:
        fijar_empresa(usuarios, cuenta.empresa_id)
        version = cuentas.cambiar_clave(usuarios, cuenta.cuenta_id, datos.nueva)
        actividad.anotar(usuarios, cuenta.empresa_id, direccion, N_("Recuperó su clave"))
    frenos.liberar("entrar", direccion)
    return _ingresar(pedido, respuesta, cuenta.empresa_id, cuenta.cuenta_id, version)


def actual_sin_comprobante(pedido: Request) -> Sesion:
    """Recién creada la sesión, el navegador todavía no tiene el comprobante."""
    pedido.scope["method"] = "GET"
    return actual(pedido)


@router.get("/sesion")
def quien_soy(pedido: Request, sesion: Sesion = Depends(actual)):
    return quien(sesion, pedido)


@router.delete("/sesion", status_code=204)
def salir(pedido: Request, sesion: Sesion = Depends(actual)):
    """Sale en todos los navegadores donde esta cuenta estaba adentro."""
    with _transaccion() as usuarios:
        fijar_empresa(usuarios, sesion.empresa_id)
        usuarios.execute(text("UPDATE cuentas SET version = version + 1 WHERE cuenta_id = :i"),
                         {"i": sesion.cuenta_id})
    pedido.session.clear()


class Idioma(BaseModel):
    idioma: Literal["es", "en", "pt"]


@router.put("/sesion/idioma", status_code=204)
def cambiar_de_idioma(datos: Idioma, sesion: Sesion = Depends(actual)):
    with _transaccion() as usuarios:
        fijar_empresa(usuarios, sesion.empresa_id)
        usuarios.execute(text("UPDATE cuentas SET idioma = :l WHERE cuenta_id = :i"),
                         {"l": datos.idioma, "i": sesion.cuenta_id})


class Claves(BaseModel):
    actual: str = Field(max_length=cuentas.LARGO_MAXIMO)
    nueva: str = Field(max_length=cuentas.LARGO_MAXIMO)
    codigo: str = Field(default="", max_length=12)


def _comprobar_clave(sesion: Sesion, clave: str) -> None:
    try:
        with _transaccion() as usuarios:
            cuenta = cuentas.entrar(usuarios, sesion.correo, clave)
    except cuentas.Frenado:
        raise HTTPException(429, tr(_FRENADO)) from None
    if cuenta is None:
        raise HTTPException(422, tr("La clave actual no es correcta"))


@router.put("/sesion/clave")
def cambiar_mi_clave(claves: Claves, pedido: Request, respuesta: Response,
                     sesion: Sesion = Depends(actual)):
    _comprobar_clave(sesion, claves.actual)
    if claves.nueva == claves.actual:
        raise HTTPException(422, tr("La clave nueva tiene que ser distinta"))
    try:
        cuentas.validar_clave(claves.nueva)
    except cuentas.Invalido as error:
        raise HTTPException(422, str(error)) from None
    # Con clave provisoria ya se pidió un código al entrar: no se pide otro.
    if correo.configurado() and not sesion.debe_cambiar:
        if not claves.codigo:
            with _transaccion() as usuarios:
                fijar_empresa(usuarios, sesion.empresa_id)
                codigos.emitir(usuarios, sesion.empresa_id, sesion.cuenta_id, "clave", sesion.correo)
            return {"codigo_requerido": True}
        codigos.verificar(sesion.empresa_id, sesion.cuenta_id, "clave", claves.codigo)
    with _transaccion() as usuarios:
        fijar_empresa(usuarios, sesion.empresa_id)
        version = cuentas.cambiar_clave(usuarios, sesion.cuenta_id, claves.nueva)
        actividad.anotar(usuarios, sesion.empresa_id, sesion.correo, N_("Cambió su clave"))
    sesion.debe_cambiar = False
    return _ingresar(pedido, respuesta, sesion.empresa_id, sesion.cuenta_id, version)


class CorreoNuevo(BaseModel):
    correo: str = Field(max_length=256)
    clave: str = Field(max_length=cuentas.LARGO_MAXIMO)


@router.put("/sesion/correo")
def pedir_cambio_de_correo(datos: CorreoNuevo, sesion: Sesion = Depends(actual)):
    """El código va al correo nuevo: recién al confirmarlo se cambia."""
    if not correo.configurado():
        raise HTTPException(503, tr("No disponible: falta configurar el correo"))
    _comprobar_clave(sesion, datos.clave)
    try:
        nuevo = cuentas.normalizar(datos.correo)
    except cuentas.Invalido as error:
        raise HTTPException(422, str(error)) from None
    if nuevo == sesion.correo:
        raise HTTPException(422, tr("Ese ya es tu correo"))
    with _transaccion() as usuarios:
        fijar_empresa(usuarios, sesion.empresa_id)
        codigos.emitir(usuarios, sesion.empresa_id, sesion.cuenta_id, "correo", nuevo, dato=nuevo)
    return {"codigo_requerido": True}


class Confirmacion(BaseModel):
    codigo: str = Field(max_length=12)


@router.post("/sesion/correo/confirmar")
def cambiar_de_correo(datos: Confirmacion, pedido: Request, respuesta: Response,
                      despues: BackgroundTasks, sesion: Sesion = Depends(actual)):
    nuevo = codigos.verificar(sesion.empresa_id, sesion.cuenta_id, "correo", datos.codigo)
    try:
        with _transaccion() as usuarios:
            fijar_empresa(usuarios, sesion.empresa_id)
            version = usuarios.execute(text(
                "UPDATE cuentas SET correo = :c, version = version + 1 WHERE cuenta_id = :i "
                "RETURNING version"), {"c": nuevo, "i": sesion.cuenta_id}).scalar_one()
            actividad.anotar(usuarios, sesion.empresa_id, sesion.correo, N_("Cambió su correo"), nuevo)
    except IntegrityError:
        raise HTTPException(409, tr("Ya hay una cuenta con ese correo")) from None
    despues.add_task(_avisar, sesion.correo, nuevo)
    return _ingresar(pedido, respuesta, sesion.empresa_id, sesion.cuenta_id, version)


def _avisar(anterior: str, nuevo: str) -> None:
    try:
        correo.enviar(anterior, tr("Argos: cambiaron el correo de tu cuenta"),
                      tr("Tu cuenta ahora usa {nuevo}. Si no fuiste vos, avisá al administrador.", nuevo=nuevo))
    except correo.NoSePudo:
        log.warning("No se pudo avisar un cambio de correo")


@router.get("/usuarios")
def listar(sesion: Sesion = Depends(administrador)):
    with _transaccion() as usuarios:
        fijar_empresa(usuarios, sesion.empresa_id)
        return [dict(f) | {"soy_yo": f["cuenta_id"] == sesion.cuenta_id}
                for f in usuarios.execute(text(
                    "SELECT cuenta_id, nombre, correo, rol, activa, debe_cambiar, ultimo_acceso "
                    "FROM cuentas WHERE empresa_id = :e ORDER BY nombre"),
                    {"e": sesion.empresa_id}).mappings()]


class Invitacion(BaseModel):
    correo: str = Field(max_length=256)
    nombre: str = Field(max_length=100)


@router.post("/usuarios", status_code=201)
def invitar(invitacion: Invitacion, sesion: Sesion = Depends(administrador)):
    """Crea la cuenta con una clave al azar que se muestra una sola vez. No se manda correo."""
    provisoria = secrets.token_urlsafe(12)
    with _transaccion() as usuarios:
        fijar_empresa(usuarios, sesion.empresa_id)
        try:
            cuentas.crear(usuarios, sesion.empresa_id, invitacion.correo, invitacion.nombre,
                          provisoria, "lectura", debe_cambiar=True)
            actividad.anotar(usuarios, sesion.empresa_id, sesion.correo, N_("Creó un usuario"),
                             cuentas.normalizar(invitacion.correo))
        except cuentas.Invalido as error:
            raise HTTPException(422, str(error)) from None
    return {"clave_provisoria": provisoria}


class Cambio(BaseModel):
    activa: bool | None = None
    restablecer: bool = False


@router.patch("/usuarios/{cuenta_id}")
def cambiar(cuenta_id: uuid.UUID, cambio: Cambio, sesion: Sesion = Depends(administrador)):
    if cuenta_id == sesion.cuenta_id:
        raise HTTPException(422, tr("No podés cambiar tu propia cuenta: que lo haga otro administrador"))
    # Sin nada que cambiar igual cerraría sus sesiones y anotaría que se desactivó.
    if cambio.activa is None and not cambio.restablecer:
        raise HTTPException(422, tr("No hay nada que cambiar"))
    provisoria = secrets.token_urlsafe(12) if cambio.restablecer else None
    with _transaccion() as usuarios:
        fijar_empresa(usuarios, sesion.empresa_id)
        hecho = usuarios.execute(text(
            "UPDATE cuentas SET activa = coalesce(:a, activa), "
            "version = version + 1 WHERE cuenta_id = :i AND empresa_id = :e AND rol = 'lectura'"
        ), {"a": cambio.activa, "i": cuenta_id, "e": sesion.empresa_id}).rowcount
        if not hecho:
            raise HTTPException(404, tr("No existe la cuenta"))
        if provisoria:
            cuentas.cambiar_clave(usuarios, cuenta_id, provisoria, debe_cambiar=True)
        de_quien = usuarios.execute(text("SELECT correo FROM cuentas WHERE cuenta_id = :i"),
                                    {"i": cuenta_id}).scalar_one()
        que = (N_("Restableció una clave") if provisoria else
               N_("Reactivó un usuario") if cambio.activa else N_("Desactivó un usuario"))
        actividad.anotar(usuarios, sesion.empresa_id, sesion.correo, que, de_quien)
    return {"clave_provisoria": provisoria}
