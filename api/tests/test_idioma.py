"""Los tres idiomas: nada sin traducir y "no lo sé" nunca suena a "no afecta"."""
import ast
import re
import uuid
from datetime import datetime, timezone
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from test_login import entrar, limpiar_frenos, nueva_cuenta

from app import consecuencias, idioma, main, reportes
from app.db import CENTRAL, USUARIOS, fijar_empresa, motor
from app.textos import TEXTOS

APP = Path(idioma.__file__).parent
PLANTILLA = (APP / "plantillas" / "reporte.html").read_text()


def _llamadas(nombres):
    for archivo in sorted(APP.glob("*.py")):
        for n in ast.walk(ast.parse(archivo.read_text())):
            if isinstance(n, ast.Call) and getattr(n.func, "id", None) in nombres:
                yield archivo.name, n


def claves():
    salida = {n.args[0].value for _, n in _llamadas({"tr", "N_"})
              if n.args and isinstance(n.args[0], ast.Constant)}
    salida |= {m.replace("\\'", "'") for m in re.findall(r'\btr\("((?:[^"\\]|\\.)*)"', PLANTILLA)}
    return salida | set(consecuencias._FRASES)


def test_no_hay_claves_sin_traducir_ni_de_mas():
    assert claves() - set(TEXTOS) == set()
    assert set(TEXTOS) - claves() == set()


def test_ningun_mensaje_de_error_se_escribe_sin_traducir():
    sueltos = []
    for archivo, n in _llamadas({"HTTPException", "ArchivoInvalido"}):
        mensaje = n.args[-1] if n.args else None
        if isinstance(mensaje, ast.JoinedStr) or (
                isinstance(mensaje, ast.Constant) and isinstance(mensaje.value, str)):
            sueltos.append(f"{archivo}:{n.lineno}")
    assert sueltos == []


@pytest.mark.parametrize("es", sorted(TEXTOS))
def test_las_traducciones_conservan_las_variables(es):
    variables = sorted(re.findall(r"\{\w+\}", es))
    for traducido in TEXTOS[es]:
        assert traducido.strip() and sorted(re.findall(r"\{\w+\}", traducido)) == variables


def test_no_lo_se_no_suena_a_que_esta_bien():
    assert TEXTOS["No lo sé"] == ("I don't know", "Não sei")
    for es, (en, pt) in TEXTOS.items():
        if "no lo sé" in es.lower():
            assert "don't know" in en.lower() and "não sei" in pt.lower(), es


@pytest.fixture
def sin_frenos():
    limpiar_frenos()
    yield
    limpiar_frenos()


@pytest.mark.parametrize("cookie,mensaje", [
    (None, "El correo o la clave no son correctos"),
    ("en", "The email or password is not correct"),
    ("pt", "O e-mail ou a senha não estão corretos"),
    ("xx", "El correo o la clave no son correctos"),
])
def test_la_api_contesta_en_el_idioma_elegido(sin_frenos, cookie, mensaje):
    cliente = TestClient(main.app)
    if cookie:
        cliente.cookies.set("argos_idioma", cookie)
    r = cliente.post("/sesion", json={"correo": "nadie@prueba.test", "clave": "x" * 20})
    assert r.status_code == 401 and r.json()["detail"] == mensaje


def test_el_idioma_se_guarda_en_la_cuenta(sin_frenos, empresa_confirmada):
    correo = nueva_cuenta(empresa_confirmada("Idioma"), "lectura")
    cliente = entrar(correo)
    assert cliente.get("/sesion").json()["idioma"] == "es"
    assert cliente.put("/sesion/idioma", json={"idioma": "pt"}).status_code == 204
    assert entrar(correo).get("/sesion").json()["idioma"] == "pt"
    assert cliente.put("/sesion/idioma", json={"idioma": "fr"}).status_code == 422


@pytest.mark.parametrize("lengua,titulo,desconocido", [
    ("en", "Detail by computer", "Program not recognized"),
    ("pt", "Detalhe por computador", "Programa não reconhecido"),
])
def test_el_reporte_sale_en_el_idioma(empresa_confirmada, cliente_de, lengua, titulo, desconocido):
    eid = str(empresa_confirmada("Reporte " + lengua))
    csv = ("identificador;equipo;grupo;sistema;version_sistema;programa;version;origen\n"
           "a;PC-1;Ventas;windows 11;25H2;Cosa Rara;1.0;\n")
    cliente_de.post(f"/empresas/{eid}/carga", content=csv.encode(),
                    headers={"Content-Type": "text/csv"})
    idioma.fijar(lengua)
    try:
        with motor(CENTRAL, "api").connect() as central, \
                motor(USUARIOS, "api").begin() as usuarios:
            fijar_empresa(usuarios, uuid.UUID(eid))
            datos = reportes.armar(central, usuarios, "equipos", None, datetime.now(timezone.utc))
        html = reportes.a_html(datos)
    finally:
        idioma.fijar(None)
    assert f'lang="{lengua}"' in html and titulo in html and desconocido in html
    for resto in ("Lo que no sabemos", "Programa no reconocido", "No lo sé", "Última actualización"):
        assert resto not in html
