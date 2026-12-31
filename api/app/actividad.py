"""Quién hizo qué en cada empresa."""
from sqlalchemy import Connection, text


def anotar(usuarios: Connection, empresa_id, quien: str, accion: str, detalle: str = "") -> None:
    """`usuarios` con la empresa ya fijada: se anota en la misma transacción que el cambio."""
    usuarios.execute(text(
        "INSERT INTO actividad (empresa_id, quien, accion, detalle) VALUES (:e, :q, :a, :d)"),
        {"e": empresa_id, "q": quien, "a": accion, "d": detalle[:300]})


def ver(usuarios: Connection) -> list[dict]:
    return [dict(f) for f in usuarios.execute(text(
        "SELECT momento, quien, accion, detalle FROM actividad "
        "ORDER BY momento DESC, actividad_id DESC LIMIT 100")).mappings()]
