import json
import uuid
from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient

from app import consecuencias, lectores, reportes
from app.db import USUARIOS, fijar_empresa, motor
from app.main import app
from sqlalchemy import text

cliente = TestClient(app)


def test_frases_segun_el_tipo_y_nunca_como_algo_seguro():
    assert "ejecutar código" in consecuencias.frases(["CWE-416"])[0]
    assert consecuencias.frases(["CWE-99999"]) == [] == consecuencias.frases([])
    todas = list(consecuencias._FRASES) + consecuencias.de_kev(True, True)[1:]
    assert all("podría" in f for f in todas)
    assert consecuencias.de_kev(False, True) == []
    assert len(consecuencias.de_kev(True, None)) == 1


def test_detalle_de_cve_list():
    registro = {
        "cveMetadata": {"cveId": "CVE-2024-0001", "state": "PUBLISHED",
                        "datePublished": "2024-05-01T10:00:00Z"},
        "containers": {
            "cna": {"descriptions": [{"value": "Use after free"}],
                    "problemTypes": [{"descriptions": [{"description": "n/a"}]}]},
            "adp": [{"problemTypes": [{"descriptions": [{"cweId": "CWE-416"}]}],
                     "metrics": [{"cvssV3_1": {"baseScore": 9.6}}]}],
        },
    }
    assert lectores.leer_detalle(registro) == {
        "cve": "CVE-2024-0001", "descripcion": "Use after free", "cwes": ["CWE-416"],
        "gravedad": 9.6, "publicada": "2024-05-01"}
    registro["cveMetadata"]["state"] = "REJECTED"
    assert lectores.leer_detalle(registro) is None


@pytest.mark.parametrize("url", [
    "https://example.com/x.png", "file:///etc/passwd",
    reportes.FUENTES_LETRA.as_uri() + "/../app/db.py",
    reportes.FUENTES_LETRA.as_uri() + "/%2e%2e/app/db.py",
])
def test_el_pdf_no_carga_nada_de_afuera(url):
    with pytest.raises(ValueError):
        reportes.SoloLetras(allowed_protocols=["file"]).fetch(url)


def test_un_pdf_con_un_recurso_externo_no_lo_incluye(caplog):
    pdf = reportes.a_pdf('<img src="file:///etc/hostname"><p>hola</p>')
    assert pdf.startswith(b"%PDF") and "no permitido" in caplog.text


@pytest.fixture
def empresa():
    """Empresa confirmada con un equipo de nombre hostil; se borra al terminar."""
    r = cliente.post("/empresas", json={"nombre": f"Prueba reportes {uuid.uuid4()}"})
    eid = r.json()["empresa_id"]
    csv = ("identificador;equipo;grupo;sistema;version_sistema;programa;version;origen\n"
           'a;<img src="file:///etc/passwd">;<b>Grupo</b>;windows 11;25H2;'
           "{{ 7*7 }};1.0;\n")
    cliente.post(f"/empresas/{eid}/carga", content=csv.encode(),
                 headers={"Content-Type": "text/csv"})
    yield eid
    api = motor(USUARIOS, "api")
    with api.begin() as c:
        fijar_empresa(c, uuid.UUID(eid))
        c.execute(text("DELETE FROM empresas"))
    api.dispose()


@pytest.mark.parametrize("tipo", list(reportes.TIPOS))
def test_cada_reporte_se_guarda_y_se_descarga_igual(empresa, tipo):
    r = cliente.post(f"/empresas/{empresa}/reportes", json={"tipo": tipo})
    assert r.status_code == 201
    ruta = f"/empresas/{empresa}/reportes/{r.json()['reporte_id']}.pdf"
    uno, otro = cliente.get(ruta), cliente.get(ruta)
    assert uno.content.startswith(b"%PDF") and uno.content == otro.content
    assert uno.headers["content-type"] == "application/pdf"
    assert [x["tipo"] for x in cliente.get(f"/empresas/{empresa}/reportes").json()] == [tipo]


def test_otra_empresa_no_descarga_el_reporte(empresa):
    rid = cliente.post(f"/empresas/{empresa}/reportes",
                       json={"tipo": "direccion"}).json()["reporte_id"]
    otra = cliente.post("/empresas", json={"nombre": f"Otra {uuid.uuid4()}"}).json()["empresa_id"]
    try:
        assert cliente.get(f"/empresas/{otra}/reportes/{rid}.pdf").status_code == 404
        assert cliente.get(f"/empresas/{otra}/reportes").json() == []
    finally:
        api = motor(USUARIOS, "api")
        with api.begin() as c:
            fijar_empresa(c, uuid.UUID(otra))
            c.execute(text("DELETE FROM empresas"))
        api.dispose()


def test_lo_que_viene_del_archivo_se_escapa_y_lo_desconocido_va_aparte(empresa):
    from app.db import CENTRAL
    with motor(CENTRAL, "api").connect() as central, motor(USUARIOS, "api").begin() as usuarios:
        fijar_empresa(usuarios, uuid.UUID(empresa))
        datos = reportes.armar(central, usuarios, "equipos", None, datetime.now(timezone.utc))
    html = reportes.a_html(json.loads(json.dumps(datos, default=str)))
    assert "<img" not in html and "&lt;img" in html and "&lt;b&gt;Grupo" in html
    assert "{{ 7*7 }}" in html
    assert datos["por_estado"]["no_lo_se"] == 1 and len(datos["sin_saber"]) == 1
    assert "Lo que no sabemos" in html and "Programa no reconocido" in html


def test_tipo_o_grupo_inexistente(empresa):
    assert cliente.post(f"/empresas/{empresa}/reportes", json={"tipo": "x"}).status_code == 422
    assert cliente.post(f"/empresas/{empresa}/reportes",
                        json={"tipo": "direccion", "grupo_id": str(uuid.uuid4())}).status_code == 404
