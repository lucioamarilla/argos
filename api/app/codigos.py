"""Códigos de un solo uso por correo y navegadores ya confirmados."""
import hashlib
import os
import secrets
import uuid

from fastapi import HTTPException, Request, Response
from itsdangerous import BadData, URLSafeTimedSerializer
from sqlalchemy import Connection, text

from app import correo, frenos
from app.db import USUARIOS, fijar_empresa
from app.idioma import N_, tr

MINUTOS, INTENTOS = 10, 5
DIAS_CONFIANZA = 90
# Firma las cookies. Sin ARGOS_SECRETO, cada reinicio cierra sesiones y olvida navegadores.
SECRETO = os.environ.get("ARGOS_SECRETO") or secrets.token_urlsafe(48)
_firma = URLSafeTimedSerializer(SECRETO, salt="navegador")
_PARA = {"entrar": N_("entrar desde un navegador nuevo"), "recuperar": N_("cambiar tu clave olvidada"),
         "clave": N_("cambiar tu clave"), "correo": N_("usar este correo en tu cuenta")}
_MAL = N_("El código no es correcto o venció.")


def _resumen(secreto: str) -> str:
    return hashlib.sha256(secreto.encode()).hexdigest()


def _transaccion():
    from app import main
    return main.transaccion(USUARIOS)


def emitir(usuarios: Connection, empresa_id, cuenta_id, proposito: str, destino: str,
           dato: str | None = None) -> None:
    """Manda un código nuevo, que anula el anterior. `usuarios` con la empresa ya fijada."""
    try:
        frenos.reservar("envio", f"{cuenta_id} {proposito}")
    except frenos.Frenado:
        raise HTTPException(429, tr("Ya se mandaron varios códigos. Esperá 15 minutos.")) from None
    codigo = f"{secrets.randbelow(10**6):06d}"
    usuarios.execute(text(
        "INSERT INTO codigos (empresa_id, cuenta_id, proposito, resumen, dato, vence) VALUES "
        "(:e, :c, :p, :r, :d, now() + make_interval(mins => :m)) "
        "ON CONFLICT (cuenta_id, proposito) DO UPDATE SET resumen = excluded.resumen, "
        "dato = excluded.dato, intentos = 0, vence = excluded.vence"),
        {"e": empresa_id, "c": cuenta_id, "p": proposito, "r": _resumen(codigo), "d": dato,
         "m": MINUTOS})
    try:
        correo.enviar(destino, tr("Argos: tu código"),
                      tr("Tu código para {para} es {codigo}. Vale {minutos} minutos.\nSi no fuiste vos, no lo compartas y cambiá tu clave.",
                         para=tr(_PARA[proposito]), codigo=codigo, minutos=MINUTOS))
    except correo.NoSePudo:
        raise HTTPException(502, tr("No se pudo mandar el correo. Probá más tarde.")) from None


def verificar(empresa_id: uuid.UUID, cuenta_id: uuid.UUID, proposito: str,
              codigo: str) -> str | None:
    """Gasta el código y devuelve su dato. 422 si no sirve."""
    # El intento se anota aparte, para que quede aunque el código esté mal.
    with _transaccion() as usuarios:
        fijar_empresa(usuarios, empresa_id)
        fila = usuarios.execute(text(
            "UPDATE codigos SET intentos = intentos + 1 WHERE cuenta_id = :c AND proposito = :p "
            "AND vence > now() AND intentos < :t RETURNING resumen, dato"),
            {"c": cuenta_id, "p": proposito, "t": INTENTOS}).first()
    if fila is None or not secrets.compare_digest(fila.resumen, _resumen(codigo.strip())):
        raise HTTPException(422, tr(_MAL))
    with _transaccion() as usuarios:
        fijar_empresa(usuarios, empresa_id)
        if not usuarios.execute(text(
                "DELETE FROM codigos WHERE cuenta_id = :c AND proposito = :p AND resumen = :r"),
                {"c": cuenta_id, "p": proposito, "r": fila.resumen}).rowcount:
            raise HTTPException(422, tr(_MAL))
    return fila.dato


def _cookie(cuenta_id) -> str:
    return f"argos_nav_{uuid.UUID(str(cuenta_id)).hex[-12:]}"


def confiar(respuesta: Response, cuenta_id, clave_guardada: str) -> None:
    """Recuerda el navegador. Cambiar la clave lo olvida."""
    respuesta.set_cookie(
        _cookie(cuenta_id), _firma.dumps([str(cuenta_id), _resumen(clave_guardada)[:16]]),
        max_age=DIAS_CONFIANZA * 86400, httponly=True, samesite="strict",
        secure=os.environ.get("ARGOS_COOKIE_SEGURA") == "1")


def es_confiable(pedido: Request, cuenta_id, clave_guardada: str) -> bool:
    try:
        dato = _firma.loads(pedido.cookies.get(_cookie(cuenta_id), ""),
                            max_age=DIAS_CONFIANZA * 86400)
    except BadData:
        return False
    return dato == [str(cuenta_id), _resumen(clave_guardada)[:16]]
