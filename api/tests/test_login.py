"""El login de verdad, sin sesiones simuladas."""
import json
import uuid

import pytest
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient
from sqlalchemy import text

from app import cuentas, frenos, main, sesiones
from app.db import USUARIOS, fijar_empresa, motor

CLAVE = "una-clave-de-prueba-larga"
CSV = ("identificador;equipo;grupo;sistema;version_sistema;programa;version;origen\n"
       "a;{};Ventas;windows 11;25H2;Google Chrome;1.0.0.0;\n")


def nueva_cuenta(empresa_id, rol="administrador"):
    correo = f"{uuid.uuid4().hex}@prueba.test"
    api = motor(USUARIOS, "api")
    with api.begin() as c:
        fijar_empresa(c, empresa_id)
        cuentas.crear(c, empresa_id, correo, "Persona de prueba", CLAVE, rol)
    api.dispose()
    return correo


def entrar(correo, clave=CLAVE):
    """Cliente con la sesión abierta y el comprobante puesto."""
    cliente = TestClient(main.app)
    r = cliente.post("/sesion", json={"correo": correo, "clave": clave})
    assert r.status_code == 200, r.text
    cliente.headers["X-CSRF-Token"] = r.json()["csrf"]
    return cliente


def subir(cliente, nombre):
    return cliente.post("/carga", content=CSV.format(nombre).encode(),
                        headers={"content-type": "text/csv"})


def limpiar_frenos():
    api = motor(USUARIOS, "api")
    with api.begin() as c:
        c.execute(text("SELECT set_config('app.frenos', 'si', true)"))
        c.execute(text("DELETE FROM frenos"))
    api.dispose()


@pytest.fixture(autouse=True)
def sin_fallos_previos():
    limpiar_frenos()
    yield
    limpiar_frenos()


def _rutas(rutas):
    for r in rutas:
        if isinstance(r, APIRoute):
            yield r
        elif original := getattr(r, "original_router", None):
            yield from _rutas(original.routes)


ABIERTAS = {("/sesion", "POST"), ("/recuperar", "POST"), ("/recuperar/confirmar", "POST"), ("/registro", "GET"), ("/solicitudes", "POST"),
            ("/solicitudes/confirmar", "POST"), ("/clave-nueva", "POST")}


def test_sin_sesion_no_se_entra_a_ninguna_ruta():
    cliente = TestClient(main.app)
    vistas = 0
    for ruta in _rutas(main.app.routes):
        for metodo in ruta.methods:
            if ruta.path == "/salud" or (ruta.path, metodo) in ABIERTAS:
                continue
            camino = ruta.path.replace("{sistema}", "linux").replace("{cve}", "CVE-2024-0001")
            while "{" in camino:
                camino = camino[:camino.index("{")] + str(uuid.uuid4()) + camino[camino.index("}") + 1:]
            assert cliente.request(metodo, camino).status_code == 401, (metodo, ruta.path)
            vistas += 1
    assert vistas >= 18
    assert cliente.get("/openapi.json").status_code == 404


def test_entrar_fallar_y_frenar(empresa_confirmada):
    correo = nueva_cuenta(empresa_confirmada())
    cliente = TestClient(main.app)
    mal = cliente.post("/sesion", json={"correo": correo, "clave": "otra"})
    nadie = cliente.post("/sesion", json={"correo": "nadie@prueba.test", "clave": "otra"})
    assert (mal.status_code, mal.json()) == (401, nadie.json()) and nadie.status_code == 401
    r = cliente.post("/sesion", json={"correo": correo.upper(), "clave": CLAVE})
    cookie = r.headers["set-cookie"].lower()
    assert r.status_code == 200 and "httponly" in cookie and "samesite=strict" in cookie
    assert "clave" not in r.json()
    for _ in range(cuentas.INTENTOS):
        cliente.post("/sesion", json={"correo": correo, "clave": "otra"})
    assert cliente.post("/sesion", json={"correo": correo, "clave": CLAVE}).status_code == 429


def test_la_clave_se_guarda_con_argon2(empresa_confirmada):
    e = empresa_confirmada()
    correo = nueva_cuenta(e)
    api = motor(USUARIOS, "api")
    with api.begin() as c:
        fijar_empresa(c, e)
        guardada = c.execute(text("SELECT clave FROM cuentas WHERE correo = :c"),
                             {"c": correo}).scalar_one()
    api.dispose()
    assert guardada.startswith("$argon2id$") and CLAVE not in guardada


def test_sin_comprobante_no_se_cambia_nada_y_salir_invalida(empresa_confirmada):
    cliente = entrar(nueva_cuenta(empresa_confirmada()))
    token = cliente.headers.pop("X-CSRF-Token")
    assert subir(cliente, "PC").status_code == 403
    cliente.headers["X-CSRF-Token"] = token
    assert subir(cliente, "PC").status_code == 200
    copia = dict(cliente.cookies)
    assert cliente.delete("/sesion").status_code == 204
    robada = TestClient(main.app, cookies=copia)
    assert robada.get("/resumen").status_code == 401


def test_lectura_mira_pero_no_carga_ni_administra(empresa_confirmada):
    e = empresa_confirmada()
    cliente = entrar(nueva_cuenta(e, "lectura"))
    assert cliente.get("/resumen").status_code == 200
    assert cliente.get("/usuarios").status_code == 403
    assert subir(cliente, "PC").status_code == 403
    assert cliente.post("/fuentes/actualizar").status_code == 403
    assert cliente.post("/usuarios", json={
        "correo": "x@prueba.test", "nombre": "x", "rol": "administrador"}).status_code == 403


def test_nada_de_otra_empresa_se_ve_se_baja_ni_se_toca(empresa_confirmada):
    a, b = empresa_confirmada("A"), empresa_confirmada("B")
    de_a, correo_b = entrar(nueva_cuenta(a)), nueva_cuenta(b)
    de_b = entrar(correo_b)
    assert subir(de_a, "PC-SECRETA-DE-A").status_code == 200
    grupo = de_a.get("/grupos").json()[0]["grupo_id"]
    pc = de_a.get(f"/grupos/{grupo}").json()["equipos"][0]["equipo_id"]
    programa = de_a.get(f"/equipos/{pc}").json()["programas"][0]["programa_id"]
    reporte = de_a.post("/reportes", json={"tipo": "equipos"}).json()["reporte_id"]
    cuenta_a = de_a.get("/usuarios").json()[0]["cuenta_id"]
    assert de_a.get(f"/reportes/{reporte}.pdf").status_code == 200

    for ruta in (f"/grupos/{grupo}", f"/equipos/{pc}", f"/programas/{programa}",
                 f"/reportes/{reporte}.pdf"):
        assert de_b.get(ruta).status_code == 404, ruta
    assert de_b.get("/grupos").json() == [] == de_b.get("/reportes").json()
    assert de_b.get("/historial").json()["eventos"] == []
    assert [u["correo"] for u in de_b.get("/usuarios").json()] == [correo_b]
    for ruta in ("/resumen", "/cve/CVE-2024-4671"):
        assert "PC-SECRETA-DE-A" not in json.dumps(de_b.get(ruta).json())
    assert de_b.post("/reportes", json={"tipo": "equipos", "grupo_id": grupo}).status_code == 404
    assert de_b.patch(f"/usuarios/{cuenta_a}", json={"restablecer": True}).status_code == 404
    # Mandar la empresa a mano no sirve: la dirección ya no la lleva y el resto se ignora.
    assert de_b.get("/resumen", params={"empresa_id": str(a)}).json()["equipos_total"] == 0
    assert de_b.get(f"/empresas/{a}/resumen").status_code == 404
    assert de_a.get("/resumen").json()["equipos_total"] == 1


def test_invitar_obliga_a_cambiar_la_clave_provisoria(empresa_confirmada):
    admin = entrar(nueva_cuenta(empresa_confirmada()))
    correo = f"{uuid.uuid4().hex}@prueba.test"
    provisoria = admin.post("/usuarios", json={
        "correo": correo, "nombre": "Invitada", "rol": "lectura"}).json()["clave_provisoria"]
    nueva = entrar(correo, provisoria)
    assert nueva.get("/resumen").status_code == 403
    r = nueva.put("/sesion/clave", json={"actual": provisoria, "nueva": "corta"})
    assert r.status_code == 422
    r = nueva.put("/sesion/clave", json={"actual": provisoria, "nueva": CLAVE})
    assert r.status_code == 200 and not r.json()["debe_cambiar"]
    nueva.headers["X-CSRF-Token"] = r.json()["csrf"]
    assert nueva.get("/resumen").status_code == 200


def test_una_empresa_solo_crea_y_maneja_cuentas_de_lectura(empresa_confirmada):
    e = empresa_confirmada()
    admin = entrar(nueva_cuenta(e))
    nueva_cuenta(e)                                       # otro administrador, de antes
    correo = f"{uuid.uuid4().hex}@prueba.test"
    admin.post("/usuarios", json={"correo": correo, "nombre": "x", "rol": "administrador"})
    lista = admin.get("/usuarios").json()
    assert next(u for u in lista if u["correo"] == correo)["rol"] == "lectura"
    otro = next(u for u in lista if u["rol"] == "administrador" and not u["soy_yo"])
    assert admin.patch(f"/usuarios/{otro['cuenta_id']}", json={"activa": False}).status_code == 404


def test_desactivar_corta_la_sesion_y_no_se_puede_a_uno_mismo(empresa_confirmada):
    e = empresa_confirmada()
    admin, correo = entrar(nueva_cuenta(e)), nueva_cuenta(e, "lectura")
    otra = entrar(correo)
    lista = admin.get("/usuarios").json()
    quien = {u["soy_yo"]: u["cuenta_id"] for u in lista}
    assert admin.patch(f"/usuarios/{quien[True]}", json={"activa": False}).status_code == 422
    assert admin.patch(f"/usuarios/{quien[False]}", json={"activa": False}).status_code == 200
    assert otra.get("/resumen").status_code == 401
    r = TestClient(main.app).post("/sesion", json={"correo": correo, "clave": CLAVE})
    assert r.status_code == 401


@pytest.mark.parametrize("cuerpo", [{}, {"activa": None, "restablecer": False}])
def test_un_cambio_vacio_no_toca_ni_anota_nada(empresa_confirmada, cuerpo):
    e = empresa_confirmada()
    admin, correo = entrar(nueva_cuenta(e)), nueva_cuenta(e, "lectura")
    otra = entrar(correo)
    cuenta = next(u["cuenta_id"] for u in admin.get("/usuarios").json() if u["correo"] == correo)
    antes = admin.get("/actividad").json()
    assert admin.patch(f"/usuarios/{cuenta}", json=cuerpo).status_code == 422
    assert otra.get("/resumen").status_code == 200
    assert admin.get("/actividad").json() == antes


def test_el_freno_queda_en_la_base_y_vence():
    for _ in range(cuentas.INTENTOS):
        frenos.reservar("entrar", "a@prueba.test")
    with pytest.raises(frenos.Frenado):
        frenos.reservar("entrar", "a@prueba.test")
    frenos.reservar("entrar", "otra@prueba.test")
    frenos.reservar("envio", "a@prueba.test")
    api = motor(USUARIOS, "api")
    with api.begin() as c:
        c.execute(text("SELECT set_config('app.frenos', 'si', true)"))
        guardado = c.execute(text("SELECT string_agg(clave, ' ') FROM frenos")).scalar_one()
        c.execute(text("DELETE FROM frenos"))
    api.dispose()
    assert "@" not in guardado                             # ni correos ni direcciones a la vista
    frenos.reservar("entrar", "a@prueba.test")


def test_un_cuerpo_enorme_se_corta_sin_leerlo():
    cliente = TestClient(main.app)
    r = cliente.post("/sesion", content=b" " * 100_000, headers={"content-type": "application/json"})
    assert r.status_code == 413
    sin_largo = cliente.post("/sesion", content=iter([b" " * 100_000] * 3),
                             headers={"content-type": "application/json"})
    assert sin_largo.status_code == 400
