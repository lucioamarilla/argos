import json
from contextlib import contextmanager

import pytest
from sqlalchemy import text

from app import carga, empresas, main
from app.db import CENTRAL, fijar_empresa

CABEZA = "identificador;equipo;grupo;sistema;version_sistema;programa;version;origen;fecha_inventario"


def csv(*filas):
    return "\n".join((CABEZA, *filas)).encode()


def fila(ident="a", equipo="PC-A", programa="Google Chrome", version="1.0.0.0", fecha=""):
    return f"{ident};{equipo};Ventas;windows 11;25H2;{programa};{version};;{fecha}"


def test_dato_vacio_o_desconocido_no_es_error():
    r = carga.leer_csv(csv("a;PC-A;Ventas;;;Programa raro;;;", fila("b", programa="", version="")))
    assert not r.errores and len(r.equipos) == 2
    assert not r.equipos[1].programas


@pytest.mark.parametrize("mala", [
    fila(programa="", version="2"),
    fila(fecha="31/12/2026"),
    fila(fecha="2999-01-01"),
    fila(version="x" * 101),
    fila(equipo="Otro nombre"),          # mismo identificador, otros datos
    fila(ident=""),                      # sin identificador: cae el equipo de ese nombre
])
def test_un_error_rechaza_el_equipo_entero(mala):
    r = carga.leer_csv(csv(fila(), mala, fila("b", "PC-B")))
    assert [e.datos["identificador"] for e in r.equipos] == ["b"]
    assert r.errores[0]["fila"] == 3 and r.rechazados == ["a"]


@pytest.mark.parametrize("archivo", [
    b"", b"\xff\xfe", b"hola;mundo\n1;2", csv(), csv(fila(), "a;PC-A;Ventas"),
    csv(fila(), 'a;"sin cerrar'), csv(fila(ident="", equipo="")), csv(fila()) + b"\0",
])
def test_archivo_que_no_se_puede_leer(archivo):
    with pytest.raises(carga.ArchivoInvalido):
        carga.leer_csv(archivo)


def equipo_json(**cambios):
    return json.dumps({"identificador": "a", "equipo": "PC-A", "grupo": "Ventas",
                       "sistema": "windows 11", "version_sistema": "25H2",
                       "programas": [{"programa": "Google Chrome", "version": None}]}
                      | cambios).encode()


def test_json():
    assert list(carga.leer_json(equipo_json()).equipos[0].programas) == [("Google Chrome", "", "")]
    assert carga.leer_json(equipo_json(programas=[])).equipos[0].programas == {}
    # Una versión numérica perdería ceros: no se acepta.
    malo = carga.leer_json(equipo_json(programas=[{"programa": "7-Zip", "version": 24.09}]))
    assert not malo.equipos and malo.errores
    for archivo in (equipo_json(programs=[]), b"[1]", b"{", b"[" * 100000):
        with pytest.raises(carga.ArchivoInvalido):
            carga.leer_json(archivo)


@pytest.fixture
def api(conectar, monkeypatch, cliente_de):
    usuarios = conectar()

    central = conectar(CENTRAL, "sync")

    @contextmanager
    def transaccion(base):
        yield central if base == CENTRAL else usuarios

    monkeypatch.setattr(main, "transaccion", transaccion)
    return cliente_de, usuarios


def subir(cliente, empresa, contenido, tipo="text/csv"):
    return cliente.post(f"/empresas/{empresa}/carga", content=contenido,
                        headers={"content-type": tipo})


def test_repetir_un_equipo_lo_actualiza(api):
    cliente, usuarios = api
    e = empresas.crear(usuarios, "Prueba de carga")
    primera = subir(cliente, e, csv(fila(), fila(programa="Programa raro"), fila("b", "PC-B"))).json()
    assert primera["equipos_creados"] == 2
    assert primera["no_reconocidos"] == [{"nombre": "Programa raro", "instalaciones": 1}]
    segunda = subir(cliente, e, equipo_json(), "application/json").json()
    assert (segunda["equipos_creados"], segunda["equipos_actualizados"]) == (0, 1)
    fijar_empresa(usuarios, e)
    cuenta = "SELECT count(*) FROM "
    assert usuarios.execute(text(cuenta + "equipos")).scalar_one() == 2
    # "a" quedó con lo del JSON y "b" no se tocó.
    assert usuarios.execute(text(cuenta + "programas_instalados")).scalar_one() == 2
    assert [(g["nombre"], g["equipos"]) for g in cliente.get(f"/empresas/{e}/grupos").json()] \
        == [("Ventas", 2)]


def test_empresas_y_limites(api, monkeypatch):
    cliente, usuarios = api
    e = empresas.crear(usuarios, "Prueba de límites")
    assert empresas.crear(usuarios, "prueba de LÍMITES") == e
    assert {"empresa_id": e, "nombre": "Prueba de límites"} in empresas.listar(usuarios)
    assert subir(cliente, e, csv(fila()), "text/plain").status_code == 415
    assert subir(cliente, e, b"nada").status_code == 422
    monkeypatch.setattr(carga, "MAX_BYTES", 10)
    assert subir(cliente, e, csv(fila())).status_code == 413


def test_el_listado_no_abre_nada_mas(conectar):
    c = conectar()
    e = "00000000-0000-0000-0000-0000000000aa"
    fijar_empresa(c, e)
    c.execute(text("INSERT INTO empresas VALUES (:e, 'Ajena')"), {"e": e})
    c.execute(text("INSERT INTO grupos (empresa_id, nombre) VALUES (:e, 'g')"), {"e": e})
    fijar_empresa(c, "00000000-0000-0000-0000-0000000000bb")
    c.execute(text("SELECT set_config('app.listar_empresas', 'si', true)"))
    assert c.execute(text("SELECT count(*) FROM empresas WHERE empresa_id = :e"),
                     {"e": e}).scalar_one() == 1
    assert c.execute(text("SELECT count(*) FROM grupos")).scalar_one() == 0
    assert c.execute(text("UPDATE empresas SET nombre = 'x'")).rowcount == 0
    assert c.execute(text("DELETE FROM empresas")).rowcount == 0


def test_revisar_no_guarda(api):
    cliente, usuarios = api
    e = empresas.crear(usuarios, "Prueba de revisión")
    archivo = csv(fila(programa="Programa raro"), fila(version=""), fila("b", "PC-B", version="x"))
    r = cliente.post(f"/empresas/{e}/carga?revisar=true", content=archivo,
                     headers={"content-type": "text/csv"}).json()
    assert (r["equipos"], r["equipos_nuevos"], r["avisos_total"]) == (2, 2, 3)
    assert {a["problema"] for a in r["avisos"]} == {
        "Programa no reconocido", "Falta la versión", "No se puede leer la versión"}
    assert cliente.get(f"/empresas/{e}/grupos").json() == []


def _inventario(**extra):
    import json
    base = {"identificador": "a", "equipo": "PC", "grupo": "G", "sistema": "ubuntu",
            "version_sistema": "24.04", "programas": []}
    return json.dumps(base | extra).encode()


def test_el_json_del_script_trae_paquetes_y_avisos():
    lectura = carga.leer_json(_inventario(
        kernel="6.8.0-1-generic", paquetes=[["bash", "5.2"], ["bash", "5.2"]],
        avisos=["No se pudo leer algo"]))
    (e,) = lectura.equipos
    assert list(e.paquetes) == [("bash", "5.2")] and e.avisos == ["No se pudo leer algo"]


@pytest.mark.parametrize("extra", [
    {"paquetes": [["bash"]]}, {"paquetes": [["../x", "1"]]}, {"paquetes": "bash"},
    {"paquetes": [["bash", 5]]}, {"avisos": ["x" * 201]}, {"avisos": [1]},
])
def test_paquetes_o_avisos_mal_formados_rechazan_el_archivo(extra):
    with pytest.raises(carga.ArchivoInvalido):
        carga.leer_json(_inventario(**extra))


def test_topes_por_empresa(api, monkeypatch):
    cliente, usuarios = api
    e = empresas.crear(usuarios, "Prueba de topes")
    monkeypatch.setattr(carga, "MAX_VERSIONES", 2)
    tres = csv(*[fila(str(i), f"PC-{i}", version=f"{i}.0") for i in range(3)])
    assert "versiones distintas" in subir(cliente, e, tres).json()["detail"]
    dos = csv(*[fila(str(i), f"PC-{i}", version=f"{i}.0") for i in range(2)])
    assert subir(cliente, e, dos).status_code == 200
    # Lo ya guardado cuenta; reemplazar un equipo, no dos veces.
    assert subir(cliente, e, csv(fila("9", "PC-9", version="9.0"))).status_code == 422
    assert subir(cliente, e, csv(fila("1", "PC-1", version="9.0"))).status_code == 200
    monkeypatch.setattr(carga, "MAX_EQUIPOS", 2)
    assert subir(cliente, e, csv(fila("5", "PC-5", version="0.0"))).status_code == 422


def test_numeros_enormes_y_texto_roto_no_dan_error_interno(api):
    cliente, usuarios = api
    e = empresas.crear(usuarios, "Prueba de basura")
    assert subir(cliente, e, b'{"identificador": %s}' % (b"9" * 5000), "application/json").status_code == 422
    roto = json.dumps({"identificador": "\ud800", "equipo": "x", "grupo": "g", "sistema": "",
                       "version_sistema": "", "programas": []}).encode()
    r = subir(cliente, e, roto, "application/json")
    assert r.status_code == 200 and r.json()["equipos_creados"] == 0
