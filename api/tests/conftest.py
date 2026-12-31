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


@pytest.fixture
def cliente_de():
    """Cliente con una sesión simulada: /empresas/{id}/x pide x como administrador de esa empresa.

    El login de verdad se prueba en test_login.py.
    """
    import uuid

    from fastapi.testclient import TestClient

    from app import main, sesiones

    elegida = {}

    class Cliente(TestClient):
        def request(self, metodo, url, **opciones):
            partes = str(url).split("/")
            if len(partes) > 3 and partes[1] == "empresas":
                elegida["e"] = uuid.UUID(partes[2])
                url = "/" + "/".join(partes[3:])
            return super().request(metodo, url, **opciones)

    def sesion():
        return sesiones.Sesion(uuid.uuid4(), elegida.get("e", uuid.uuid4()), "x", "a@b.test", "x",
                               "administrador", False)

    main.app.dependency_overrides[sesiones.actual] = sesion
    yield Cliente(main.app)
    main.app.dependency_overrides.clear()


@pytest.fixture
def empresa_confirmada():
    """Crea empresas que quedan en la base mientras dura la prueba y las borra al terminar."""
    import uuid

    from sqlalchemy import text

    from app import empresas
    from app.db import fijar_empresa

    api = motor(USUARIOS, "api")
    creadas = []

    def _crear(nombre="Prueba"):
        with api.begin() as c:
            creadas.append(empresas.crear(c, f"{nombre} {uuid.uuid4()}"))
        return creadas[-1]

    yield _crear
    for empresa_id in creadas:
        with api.begin() as c:
            fijar_empresa(c, empresa_id)
            c.execute(text("DELETE FROM empresas"))
    api.dispose()
