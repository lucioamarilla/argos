"""Cuentas: alta, claves (Argon2) y entrada. La línea de comandos crea el primer administrador.

    docker compose exec api python -m app.cuentas crear-admin "Empresa" correo@dominio "Nombre"
    docker compose exec api python -m app.cuentas cambiar-clave correo@dominio
    docker compose exec api python -m app.cuentas hacer-revisor correo@dominio
"""
import getpass
import re
import secrets
import sys
import threading
import time
import uuid

from argon2 import PasswordHasher
from argon2.exceptions import Argon2Error, InvalidHashError
from sqlalchemy import Connection, text
from sqlalchemy.exc import IntegrityError

from app import empresas
from app.db import USUARIOS, fijar_empresa, motor

ROLES = ("administrador", "lectura")
LARGO_MINIMO, LARGO_MAXIMO = 12, 128
INTENTOS, VENTANA = 5, 15 * 60
_CORREO = re.compile(r"[^@\s]{1,64}@[^@\s]{1,190}")
_hasher = PasswordHasher()
# Para que probar un correo que no existe tarde lo mismo que uno que existe.
_SIN_CUENTA = _hasher.hash(secrets.token_urlsafe(32))
# En memoria: hay un solo proceso de API. Se borra al reiniciarlo.
_fallos: dict[str, list[float]] = {}


class Invalido(ValueError):
    pass


class Frenado(Exception):
    """Demasiados intentos seguidos para ese correo."""


_candado = threading.Lock()


def normalizar(correo: str) -> str:
    correo = (correo or "").strip().lower()
    if not _CORREO.fullmatch(correo) or not correo.isprintable():
        raise Invalido("El correo no es válido")
    return correo


def validar_clave(clave: str) -> str:
    if not LARGO_MINIMO <= len(clave) <= LARGO_MAXIMO:
        raise Invalido(f"La clave tiene que tener entre {LARGO_MINIMO} y {LARGO_MAXIMO} caracteres")
    return clave


def cifrar(clave: str) -> str:
    return _hasher.hash(validar_clave(clave))


def coincide(guardada: str, clave: str) -> bool:
    if len(clave) > LARGO_MAXIMO:
        return False
    try:
        return _hasher.verify(guardada, clave)
    except (Argon2Error, InvalidHashError):
        return False


def reservar(correo: str, ahora: float | None = None, almacen: dict | None = None) -> None:
    """Anota el intento antes de verificar la clave: pedidos en paralelo no se saltean el tope."""
    ahora = time.monotonic() if ahora is None else ahora
    almacen = _fallos if almacen is None else almacen
    with _candado:
        recientes = [t for t in almacen.get(correo, ()) if ahora - t < VENTANA]
        if len(recientes) >= INTENTOS:
            raise Frenado
        if len(almacen) >= 10_000 and correo not in almacen:
            # Se descartan los vencidos y los que no llegaron al tope; un bloqueo no se borra.
            for otro, veces in list(almacen.items()):
                if len(veces) < INTENTOS or ahora - veces[-1] >= VENTANA:
                    del almacen[otro]
        almacen[correo] = [*recientes, ahora]


def entrar(usuarios: Connection, correo: str, clave: str):
    """La cuenta si el correo y la clave son correctos, o None. Levanta Frenado."""
    reservar(correo)
    usuarios.execute(text("SELECT set_config('app.correo', :c, true)"), {"c": correo})
    cuenta = usuarios.execute(text(
        "SELECT cuenta_id, empresa_id, clave, activa, version FROM cuentas WHERE correo = :c"
    ), {"c": correo}).first()
    bien = coincide(cuenta.clave if cuenta else _SIN_CUENTA, clave)
    if not (bien and cuenta and cuenta.activa):
        return None
    _fallos.pop(correo, None)
    fijar_empresa(usuarios, cuenta.empresa_id)
    usuarios.execute(text("UPDATE cuentas SET ultimo_acceso = now() WHERE cuenta_id = :i"),
                     {"i": cuenta.cuenta_id})
    return cuenta


def crear(usuarios: Connection, empresa_id: uuid.UUID, correo: str, nombre: str, clave: str,
          rol: str, debe_cambiar: bool = False) -> uuid.UUID:
    """`usuarios` tiene que venir con la empresa ya fijada."""
    nombre = (nombre or "").strip()
    if not nombre or len(nombre) > 100 or not nombre.isprintable():
        raise Invalido("Falta el nombre o no es válido")
    if rol not in ROLES:
        raise Invalido("El rol tiene que ser administrador o lectura")
    datos = {"e": empresa_id, "c": normalizar(correo), "n": nombre, "k": cifrar(clave), "r": rol,
             "d": debe_cambiar}
    try:
        with usuarios.begin_nested():
            return usuarios.execute(text(
                "INSERT INTO cuentas (empresa_id, correo, nombre, clave, rol, debe_cambiar) "
                "VALUES (:e, :c, :n, :k, :r, :d) RETURNING cuenta_id"), datos).scalar_one()
    except IntegrityError:
        raise Invalido("Ya hay una cuenta con ese correo") from None


def cambiar_clave(usuarios: Connection, cuenta_id, clave: str, debe_cambiar: bool = False) -> int:
    """Devuelve la versión nueva: las sesiones abiertas con la anterior dejan de valer."""
    return usuarios.execute(text(
        "UPDATE cuentas SET clave = :k, debe_cambiar = :d, version = version + 1 "
        "WHERE cuenta_id = :i RETURNING version"
    ), {"k": cifrar(clave), "d": debe_cambiar, "i": cuenta_id}).scalar_one()


def _pedir_clave() -> str:
    if not sys.stdin.isatty():
        return sys.stdin.readline().rstrip("\n")
    clave = getpass.getpass(f"Clave (mínimo {LARGO_MINIMO} caracteres): ")
    if getpass.getpass("Otra vez: ") != clave:
        raise Invalido("Las claves no coinciden")
    return clave


def main(argumentos: list[str]) -> None:
    api = motor(USUARIOS, "api")
    try:
        match argumentos:
            case ["crear-admin", empresa, correo, nombre]:
                clave = _pedir_clave()
                with api.begin() as c:
                    empresa_id = empresas.crear(c, empresa.strip())
                    crear(c, empresa_id, correo, nombre, clave, "administrador")
                print(f"Listo: {normalizar(correo)} administra {empresa.strip()}.")
            case ["cambiar-clave", correo]:
                correo, clave = normalizar(correo), _pedir_clave()
                with api.begin() as c:
                    c.execute(text("SELECT set_config('app.correo', :c, true)"), {"c": correo})
                    cuenta = c.execute(text("SELECT cuenta_id, empresa_id FROM cuentas "
                                            "WHERE correo = :c"), {"c": correo}).first()
                    if cuenta is None:
                        raise Invalido("No hay una cuenta con ese correo")
                    fijar_empresa(c, cuenta.empresa_id)
                    cambiar_clave(c, cuenta.cuenta_id, clave)
                print("Clave cambiada.")
            case ["hacer-revisor", correo]:
                correo = normalizar(correo)
                with api.begin() as c:
                    c.execute(text("SELECT set_config('app.correo', :c, true)"), {"c": correo})
                    cuenta = c.execute(text("SELECT cuenta_id, empresa_id FROM cuentas "
                                            "WHERE correo = :c"), {"c": correo}).first()
                    if cuenta is None:
                        raise Invalido("No hay una cuenta con ese correo")
                    fijar_empresa(c, cuenta.empresa_id)
                    c.execute(text("UPDATE cuentas SET revisor = true WHERE cuenta_id = :i"),
                              {"i": cuenta.cuenta_id})
                print(f"Listo: {correo} revisa las solicitudes de acceso.")
            case _:
                sys.exit(__doc__)
    except Invalido as error:
        sys.exit(str(error))


if __name__ == "__main__":
    main(sys.argv[1:])
