"""Quién hizo qué en cada empresa."""
import re

from sqlalchemy import Connection, text
from app.idioma import tr


def anotar(usuarios: Connection, empresa_id, quien: str, accion: str, detalle: str = "") -> None:
    """`usuarios` con la empresa ya fijada: se anota en la misma transacción que el cambio."""
    usuarios.execute(text(
        "INSERT INTO actividad (empresa_id, quien, accion, detalle) VALUES (:e, :q, :a, :d)"),
        {"e": empresa_id, "q": quien, "a": accion, "d": detalle[:300]})


def ver(usuarios: Connection) -> list[dict]:
    filas = usuarios.execute(text(
        "SELECT momento, quien, accion, detalle FROM actividad "
        "ORDER BY momento DESC, actividad_id DESC LIMIT 100")).mappings()
    return [dict(f) | {"accion": tr(f["accion"]), "detalle": _detalle(f["detalle"])} for f in filas]


def _detalle(detalle: str) -> str:
    if m := re.fullmatch(r"(\d+) nuevos, (\d+) actualizados", detalle):
        return tr("{nuevos} nuevos, {actualizados} actualizados", nuevos=m[1], actualizados=m[2])
    return detalle
