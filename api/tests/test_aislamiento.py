import uuid

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from app.db import USUARIOS, fijar_empresa, motor

TABLAS = ["empresas", "grupos", "equipos", "programas_instalados", "cola_busquedas",
          "reportes", "paquetes_instalados", "fotos", "eventos", "dias",
          "cuentas", "solicitudes", "codigos", "actividad"]


def contar(c, tabla):
    return c.execute(text(f"SELECT count(*) FROM {tabla}")).scalar_one()


def rechazado(c, sql, datos=None):
    with pytest.raises(DBAPIError) as error, c.begin_nested():
        c.execute(text(sql), datos or {})
    return error.value.orig.sqlstate


def crear_empresa(c):
    ids = {k: uuid.uuid4() for k in ("e", "g", "q")}
    fijar_empresa(c, ids["e"])
    for sql in (
        "INSERT INTO empresas (empresa_id, nombre) VALUES (:e, 'Prueba')",
        "INSERT INTO grupos (grupo_id, empresa_id, nombre) VALUES (:g, :e, 'Grupo')",
        "INSERT INTO equipos (equipo_id, empresa_id, grupo_id, identificador, nombre) "
        "VALUES (:q, :e, :g, 'id-1', 'PC')",
        "INSERT INTO programas_instalados (empresa_id, equipo_id, nombre_original) VALUES (:e, :q, 'x')",
        "INSERT INTO cola_busquedas (empresa_id, cve_id) VALUES (:e, 'CVE-2024-0001')",
        "INSERT INTO reportes (empresa_id, grupo_id, tipo, alcance, creado, datos, pdf) "
        "VALUES (:e, :g, 'direccion', 'x', now(), '{}', 'x')",
        "INSERT INTO paquetes_instalados VALUES (:e, :q, 'bash', '1')",
        "INSERT INTO fotos VALUES (:e, now(), '{}')",
        "INSERT INTO eventos (empresa_id, momento, tipo, nombre, equipos, fallas, en_ataques) "
        "VALUES (:e, now(), 'inicio', '', '{}', 0, 0)",
        "INSERT INTO dias VALUES (:e, current_date, 0, 1)",
        "INSERT INTO cuentas (empresa_id, correo, nombre, clave, rol) "
        "VALUES (:e, :e || '@prueba.test', 'x', 'x', 'lectura')",
        "INSERT INTO solicitudes (empresa_id, nombre, correo, empresa, codigo, vence) "
        "VALUES (:e, 'x', 'x@prueba.test', 'x', 'x', now())",
        "INSERT INTO codigos (empresa_id, cuenta_id, proposito, resumen, vence) "
        "SELECT empresa_id, cuenta_id, 'entrar', 'x', now() FROM cuentas WHERE empresa_id = :e",
        "INSERT INTO actividad (empresa_id, quien, accion) VALUES (:e, 'x', 'x')",
    ):
        c.execute(text(sql), ids)
    return ids


@pytest.fixture
def dos(conectar):
    c = conectar()
    a = crear_empresa(c)
    b = crear_empresa(c)
    return c, a, b


@pytest.mark.parametrize("tabla", TABLAS)
def test_cada_empresa_ve_solo_lo_suyo(dos, tabla):
    c, a, b = dos
    for propia, ajena in ((a, b), (b, a)):
        fijar_empresa(c, propia["e"])
        assert contar(c, tabla) == 1
        visibles = c.execute(text(f"SELECT empresa_id FROM {tabla}")).scalars().all()
        assert visibles == [propia["e"]] and ajena["e"] not in visibles


@pytest.mark.parametrize("tabla", TABLAS)
def test_no_se_puede_modificar_ni_borrar_lo_ajeno(dos, tabla):
    c, a, b = dos
    fijar_empresa(c, b["e"])
    de_a = {"a": a["e"]}
    cambiar = f"UPDATE {tabla} SET empresa_id = empresa_id WHERE empresa_id = :a"
    borrar = f"DELETE FROM {tabla} WHERE empresa_id = :a"
    # Un reporte guardado y lo anotado en la actividad no se modifican: ni los propios.
    if tabla in ("reportes", "actividad"):
        assert rechazado(c, cambiar, de_a) == "42501"
    else:
        assert c.execute(text(cambiar), de_a).rowcount == 0
    if tabla == "actividad":
        assert rechazado(c, borrar, de_a) == "42501"
    else:
        assert c.execute(text(borrar), de_a).rowcount == 0
    fijar_empresa(c, a["e"])
    assert contar(c, tabla) == 1


def test_no_se_puede_escribir_a_nombre_de_otra(dos):
    c, a, b = dos
    fijar_empresa(c, b["e"])
    assert rechazado(c, "INSERT INTO grupos (empresa_id, nombre) VALUES (:e, 'z')", a) == "42501"
    assert rechazado(c, "UPDATE grupos SET empresa_id = :e", a) == "42501"


def test_no_se_puede_colgar_una_fila_de_otra_empresa(dos):
    c, a, b = dos
    fijar_empresa(c, b["e"])
    datos = {"e": b["e"], "g": a["g"], "q": a["q"]}
    assert rechazado(
        c,
        "INSERT INTO equipos (empresa_id, grupo_id, identificador, nombre) VALUES (:e, :g, 'z', 'z')",
        datos,
    ) == "23503"
    assert rechazado(
        c,
        "INSERT INTO programas_instalados (empresa_id, equipo_id, nombre_original) VALUES (:e, :q, 'z')",
        datos,
    ) == "23503"


def test_sin_empresa_fijada_no_se_ve_ni_se_escribe_nada(conectar):
    c = conectar()
    for tabla in TABLAS:
        assert contar(c, tabla) == 0
    assert rechazado(c, "INSERT INTO empresas (nombre) VALUES ('z')") == "42501"


def test_la_empresa_no_queda_pegada_a_la_conexion_del_pool():
    m = motor(USUARIOS, "api", pool_size=1, max_overflow=0)
    try:
        with m.begin() as c:
            pid = c.execute(text("SELECT pg_backend_pid()")).scalar_one()
            fijar_empresa(c, uuid.uuid4())
        with m.connect() as c:
            assert c.execute(text("SELECT pg_backend_pid()")).scalar_one() == pid
            assert not c.execute(text("SELECT current_setting('app.empresa_id', true)")).scalar_one()
    finally:
        m.dispose()


def test_rol_de_la_api_no_puede_saltear_rls(conectar):
    c = conectar()
    fila = c.execute(text(
        "SELECT rolsuper, rolbypassrls, rolcreaterole FROM pg_roles WHERE rolname = current_user"
    )).one()
    assert tuple(fila) == (False, False, False)
    propias = c.execute(text(
        "SELECT count(*) FROM pg_tables WHERE pg_has_role(current_user, tableowner, 'MEMBER') "
        "AND schemaname = 'public'"
    )).scalar_one()
    assert propias == 0


def test_toda_tabla_tiene_empresa_id_y_rls_forzado(conectar):
    """Si alguien agrega una tabla sin proteger, esto falla."""
    filas = conectar().execute(text("""
        SELECT t.relname, t.relrowsecurity, t.relforcerowsecurity,
               EXISTS (SELECT 1 FROM pg_attribute a WHERE a.attrelid = t.oid
                       AND a.attname = 'empresa_id' AND NOT a.attisdropped),
               EXISTS (SELECT 1 FROM pg_policy p WHERE p.polrelid = t.oid)
        FROM pg_class t
        WHERE t.relnamespace = 'public'::regnamespace AND t.relkind IN ('r', 'p', 'v', 'm')
          AND t.relname <> 'alembic_version'
    """)).all()
    assert sorted(f[0] for f in filas) == sorted([*TABLAS, "frenos"])   # ver el test del freno
    for nombre, *protecciones in filas:
        assert all(protecciones), nombre


def test_sincronizacion_solo_toca_la_cola(dos, conectar):
    # Datos confirmados aparte no hacen falta: se revisan permisos, no filas.
    s = conectar(rol="sync")
    s.execute(text("SELECT * FROM cola_busquedas"))
    s.execute(text("UPDATE cola_busquedas SET estado = 'resuelto', resuelta = now()"))
    for tabla in (t for t in TABLAS if t != "cola_busquedas"):
        assert rechazado(s, f"SELECT * FROM {tabla}") == "42501"
    assert rechazado(s, "UPDATE cola_busquedas SET cve_id = 'CVE-2024-0002'") == "42501"
    assert rechazado(s, "DELETE FROM cola_busquedas") == "42501"


def test_sincronizacion_ve_la_cola_de_todas_las_empresas():
    """Necesita datos confirmados; los borra al terminar."""
    api, sync = motor(USUARIOS, "api"), motor(USUARIOS, "sync")
    creadas = []
    try:
        for _ in range(2):
            with api.begin() as c:
                creadas.append(crear_empresa(c)["e"])
        with sync.connect() as s:
            vistas = s.execute(text("SELECT empresa_id FROM cola_busquedas")).scalars().all()
        assert set(creadas) <= set(vistas)
    finally:
        for empresa in creadas:
            with api.begin() as c:
                fijar_empresa(c, empresa)
                c.execute(text("DELETE FROM empresas"))
        api.dispose()
        sync.dispose()


def test_el_freno_no_se_ve_sin_declararlo_ni_se_puede_alterar(conectar):
    """No es de ninguna empresa: solo lo usa el módulo que frena intentos."""
    c = conectar()
    c.execute(text("SELECT set_config('app.frenos', 'si', true)"))
    c.execute(text("INSERT INTO frenos (clave) VALUES ('x')"))
    assert rechazado(c, "UPDATE frenos SET momento = now()") == "42501"
    c.execute(text("SELECT set_config('app.frenos', '', true)"))
    assert contar(c, "frenos") == 0
