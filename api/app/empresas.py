"""Alta y listado de empresas."""
import uuid

from sqlalchemy import Connection, text

from app.db import fijar_empresa


def listar(usuarios: Connection) -> list[dict]:
    """Único lugar que ve más de una empresa: nombre e id."""
    usuarios.execute(text("SELECT set_config('app.listar_empresas', 'si', true)"))
    filas = usuarios.execute(text("SELECT empresa_id, nombre FROM empresas ORDER BY nombre"))
    return [dict(f) for f in filas.mappings()]


def crear(usuarios: Connection, nombre: str) -> uuid.UUID:
    """La da de alta y deja la transacción en esa empresa. Si ya existe, devuelve su id."""
    for existente in listar(usuarios):
        if existente["nombre"].lower() == nombre.lower():
            fijar_empresa(usuarios, existente["empresa_id"])
            return existente["empresa_id"]
    empresa_id = uuid.uuid4()
    fijar_empresa(usuarios, empresa_id)
    usuarios.execute(text("INSERT INTO empresas (empresa_id, nombre) VALUES (:e, :n)"),
                     {"e": empresa_id, "n": nombre})
    return empresa_id
