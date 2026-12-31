import os
import uuid

from sqlalchemy import URL, Connection, create_engine, text

CENTRAL = "argos_vulnerabilidades"
USUARIOS = "argos_usuarios"


def url(base: str, rol: str) -> URL:
    """rol: owner, api o sync. La clave sale de ARGOS_<ROL>_PASSWORD."""
    return URL.create(
        "postgresql+psycopg",
        username=f"argos_{rol}",
        password=os.environ[f"ARGOS_{rol.upper()}_PASSWORD"],
        host=os.environ.get("DB_HOST", "127.0.0.1"),
        port=int(os.environ.get("DB_PORT", "5432")),
        database=base,
    )


def motor(base: str, rol: str, **opciones):
    opciones.setdefault("connect_args", {"connect_timeout": 3})
    return create_engine(url(base, rol), pool_pre_ping=True, **opciones)


def fijar_empresa(conexion: Connection, empresa_id: uuid.UUID) -> None:
    """Limita la transacción actual a una empresa. Se borra al terminarla."""
    conexion.execute(
        text("SELECT set_config('app.empresa_id', :id, true)"),
        {"id": str(uuid.UUID(str(empresa_id)))},
    )
