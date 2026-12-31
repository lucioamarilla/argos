"""Entrar, salir, quién soy y administración de cuentas.

La sesión es la cookie firmada de Starlette (HttpOnly, SameSite=Strict). En cada pedido se
vuelve a mirar la cuenta: desactivarla, cambiarle la clave o salir invalida la cookie.
La empresa sale siempre de acá, nunca de un dato del navegador.
"""
import secrets
import uuid
from dataclasses import dataclass

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import text

from app import cuentas
from app.db import USUARIOS, fijar_empresa

router = APIRouter()
_FRENADO = "Demasiados intentos. Probá de nuevo en 15 minutos."
_LIBRES_CON_CLAVE_PROVISORIA = ("/sesion", "/sesion/clave")


@dataclass
class Sesion:
    cuenta_id: uuid.UUID
    empresa_id: uuid.UUID
    empresa: str
    correo: str
    nombre: str
    rol: str
    debe_cambiar: bool
    revisor: bool = False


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
        raise HTTPException(401, "Hay que entrar") from None
    if pedido.method not in ("GET", "HEAD") and not secrets.compare_digest(
            pedido.headers.get("x-csrf-token", "").encode(), csrf.encode()):
        raise HTTPException(403, "Falta el comprobante de la sesión: recargá la página")
    with _transaccion() as usuarios:
        fijar_empresa(usuarios, empresa_id)
        c = usuarios.execute(text(
            "SELECT c.correo, c.nombre, c.rol, c.debe_cambiar, c.revisor, e.nombre AS empresa FROM cuentas c "
            "JOIN empresas e USING (empresa_id) "
            "WHERE c.cuenta_id = :i AND c.activa AND c.version = :v"
        ), {"i": cuenta_id, "v": version}).first()
    if c is None:
        pedido.session.clear()
        raise HTTPException(401, "Hay que entrar de nuevo")
    if c.debe_cambiar and pedido.url.path not in _LIBRES_CON_CLAVE_PROVISORIA:
        raise HTTPException(403, "Primero cambiá la clave provisoria")
    return Sesion(cuenta_id, empresa_id, c.empresa, c.correo, c.nombre, c.rol, c.debe_cambiar, c.revisor)


def administrador(sesion: Sesion = Depends(actual)) -> Sesion:
    if sesion.rol != "administrador":
        raise HTTPException(403, "Solo un administrador puede hacer esto")
    return sesion


def _abrir(pedido: Request, cuenta_id, empresa_id, version: int) -> None:
    pedido.session.clear()
    pedido.session.update(u=str(cuenta_id), e=str(empresa_id), v=version,
                          csrf=secrets.token_urlsafe(32))


def _quien(sesion: Sesion, pedido: Request) -> dict:
    return {"empresa": sesion.empresa, "correo": sesion.correo, "nombre": sesion.nombre,
            "rol": sesion.rol, "debe_cambiar": sesion.debe_cambiar, "revisor": sesion.revisor,
            "csrf": pedido.session["csrf"]}


class Entrada(BaseModel):
    correo: str = Field(max_length=256)
    clave: str = Field(max_length=cuentas.LARGO_MAXIMO)


@router.post("/sesion")
def entrar(entrada: Entrada, pedido: Request):
    # Exigir JSON impide que otra página mande el formulario sin permiso del navegador.
    if pedido.headers.get("content-type", "").split(";")[0].strip() != "application/json":
        raise HTTPException(415, "Content-Type tiene que ser application/json")
    correo = entrada.correo.strip().lower()
    try:
        with _transaccion() as usuarios:
            cuenta = cuentas.entrar(usuarios, correo, entrada.clave)
    except cuentas.Frenado:
        raise HTTPException(429, _FRENADO) from None
    if cuenta is None:
        raise HTTPException(401, "El correo o la clave no son correctos")
    _abrir(pedido, cuenta.cuenta_id, cuenta.empresa_id, cuenta.version)
    return _quien(actual_sin_comprobante(pedido), pedido)


def actual_sin_comprobante(pedido: Request) -> Sesion:
    """Recién creada la sesión, el navegador todavía no tiene el comprobante."""
    pedido.scope["method"] = "GET"
    return actual(pedido)


@router.get("/sesion")
def quien_soy(pedido: Request, sesion: Sesion = Depends(actual)):
    return _quien(sesion, pedido)


@router.delete("/sesion", status_code=204)
def salir(pedido: Request, sesion: Sesion = Depends(actual)):
    """Sale en todos los navegadores donde esta cuenta estaba adentro."""
    with _transaccion() as usuarios:
        fijar_empresa(usuarios, sesion.empresa_id)
        usuarios.execute(text("UPDATE cuentas SET version = version + 1 WHERE cuenta_id = :i"),
                         {"i": sesion.cuenta_id})
    pedido.session.clear()


class Claves(BaseModel):
    actual: str = Field(max_length=cuentas.LARGO_MAXIMO)
    nueva: str = Field(max_length=cuentas.LARGO_MAXIMO)


@router.put("/sesion/clave")
def cambiar_mi_clave(claves: Claves, pedido: Request, sesion: Sesion = Depends(actual)):
    with _transaccion() as usuarios:
        try:
            cuenta = cuentas.entrar(usuarios, sesion.correo, claves.actual)
        except cuentas.Frenado:
            raise HTTPException(429, _FRENADO) from None
        if cuenta is None:
            raise HTTPException(422, "La clave actual no es correcta")
        if claves.nueva == claves.actual:
            raise HTTPException(422, "La clave nueva tiene que ser distinta")
        try:
            version = cuentas.cambiar_clave(usuarios, sesion.cuenta_id, claves.nueva)
        except cuentas.Invalido as error:
            raise HTTPException(422, str(error)) from None
    _abrir(pedido, sesion.cuenta_id, sesion.empresa_id, version)
    sesion.debe_cambiar = False
    return _quien(sesion, pedido)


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
    rol: str


@router.post("/usuarios", status_code=201)
def invitar(invitacion: Invitacion, sesion: Sesion = Depends(administrador)):
    """Crea la cuenta con una clave al azar que se muestra una sola vez. No se manda correo."""
    provisoria = secrets.token_urlsafe(12)
    with _transaccion() as usuarios:
        fijar_empresa(usuarios, sesion.empresa_id)
        try:
            cuentas.crear(usuarios, sesion.empresa_id, invitacion.correo, invitacion.nombre,
                          provisoria, invitacion.rol, debe_cambiar=True)
        except cuentas.Invalido as error:
            raise HTTPException(422, str(error)) from None
    return {"clave_provisoria": provisoria}


class Cambio(BaseModel):
    rol: str | None = None
    activa: bool | None = None
    restablecer: bool = False


@router.patch("/usuarios/{cuenta_id}")
def cambiar(cuenta_id: uuid.UUID, cambio: Cambio, sesion: Sesion = Depends(administrador)):
    if cuenta_id == sesion.cuenta_id:
        raise HTTPException(422, "No podés cambiar tu propia cuenta: que lo haga otro administrador")
    if cambio.rol not in (None, *cuentas.ROLES):
        raise HTTPException(422, "Rol no válido")
    provisoria = secrets.token_urlsafe(12) if cambio.restablecer else None
    with _transaccion() as usuarios:
        fijar_empresa(usuarios, sesion.empresa_id)
        hecho = usuarios.execute(text(
            "UPDATE cuentas SET rol = coalesce(:r, rol), activa = coalesce(:a, activa), "
            "version = version + 1 WHERE cuenta_id = :i AND empresa_id = :e"
        ), {"r": cambio.rol, "a": cambio.activa, "i": cuenta_id, "e": sesion.empresa_id}).rowcount
        if not hecho:
            raise HTTPException(404, "No existe la cuenta")
        if provisoria:
            cuentas.cambiar_clave(usuarios, cuenta_id, provisoria, debe_cambiar=True)
    return {"clave_provisoria": provisoria}
