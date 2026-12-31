"""Tope de intentos, guardado en la base: sobrevive a un reinicio."""
import hashlib

from sqlalchemy import Connection, text

from app.db import USUARIOS

INTENTOS, VENTANA = 5, 15 * 60


class Frenado(Exception):
    """Demasiados intentos seguidos."""


def _transaccion():
    from app import main   # las pruebas reemplazan main.transaccion
    return main.transaccion(USUARIOS)


def _abrir(usuarios: Connection, tipo: str, valor: str) -> str:
    usuarios.execute(text("SELECT set_config('app.frenos', 'si', true)"))
    return hashlib.sha256(f"{tipo}\0{valor}".encode()).hexdigest()


def reservar(tipo: str, valor: str) -> None:
    """Anota el intento en su propia transacción: queda aunque el pedido falle."""
    with _transaccion() as usuarios:
        clave = _abrir(usuarios, tipo, valor)
        # Pedidos en paralelo de la misma clave esperan turno: no se saltean el tope.
        usuarios.execute(text("SELECT pg_advisory_xact_lock(hashtext(:c))"), {"c": clave})
        usuarios.execute(text(
            "DELETE FROM frenos WHERE momento < now() - make_interval(secs => :v)"), {"v": VENTANA})
        if usuarios.execute(text("SELECT count(*) FROM frenos WHERE clave = :c"),
                            {"c": clave}).scalar_one() >= INTENTOS:
            raise Frenado
        usuarios.execute(text("INSERT INTO frenos (clave) VALUES (:c)"), {"c": clave})


def liberar(tipo: str, valor: str) -> None:
    with _transaccion() as usuarios:
        clave = _abrir(usuarios, tipo, valor)
        usuarios.execute(text("DELETE FROM frenos WHERE clave = :c"), {"c": clave})
