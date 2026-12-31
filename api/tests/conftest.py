import pytest

from app.db import CENTRAL, USUARIOS, motor


@pytest.fixture
def conectar():
    """Conexiones que se deshacen al final: las pruebas no dejan datos."""
    abiertas = []

    def _conectar(base=USUARIOS, rol="api"):
        m = motor(base, rol)
        conexion = m.connect()
        conexion.begin()
        abiertas.append((conexion, m))
        return conexion

    yield _conectar
    for conexion, m in abiertas:
        conexion.rollback()
        conexion.close()
        m.dispose()
