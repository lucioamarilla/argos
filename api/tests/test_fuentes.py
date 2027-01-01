import http.client
import io

import pytest
from sqlalchemy import text

from app import descargas, lectores, sync
from app.db import CENTRAL
from app.soporte import soporte


def registro(*versiones, estado="PUBLISHED"):
    return {
        "cveMetadata": {"cveId": "CVE-2024-0001", "state": estado, "datePublished": "2024-05-01"},
        "containers": {"cna": {"affected": [
            {"vendor": "Google", "product": "Chrome", "versions": list(versiones)}
        ]}},
    }


def test_chrome_version_igual_a_less_than_es_todo_lo_anterior():
    _, [r] = lectores.leer_cve(registro(
        {"version": "124.0.1.1", "lessThan": "124.0.1.1", "status": "affected"}))
    assert r.desde is None and r.hasta == "124.0.1.1" and not r.hasta_incluye


def test_registro_sin_versiones_queda_como_dato_faltante():
    _, [r] = lectores.leer_cve(registro({"version": "n/a", "status": "affected"}))
    assert r.tipo == "sin_dato"


def test_rechazado_no_deja_reglas():
    assert lectores.leer_cve(registro(estado="REJECTED"))[1] == []


def test_debian():
    r = lectores.leer_debian({"7zip": {"CVE-2024-0001": {"releases": {
        "bookworm": {"status": "resolved", "fixed_version": "0"},
        "trixie": {"status": "open"},
    }}}})
    assert [(x.ecosistema, x.tipo) for x in r] == [
        ("debian:12", "no_afecta"), ("debian:13", "sin_corregir")]


def test_una_fuente_vacia_es_un_error():
    with pytest.raises(ValueError):
        sync.exigir([], 1, "prueba")


def test_si_la_consulta_falla_no_se_guarda_no_encontrado(conectar, monkeypatch):
    def caida(*_):
        raise OSError("fuente caída")

    monkeypatch.setattr(sync, "bajar_json", caida)
    central = conectar(CENTRAL, "sync")
    with pytest.raises(OSError):
        sync.consultar_cve(central, "CVE-1999-9999")
    assert central.execute(text(
        "SELECT count(*) FROM consultas_cve WHERE cve_id = 'CVE-1999-9999'")).scalar_one() == 0


@pytest.mark.parametrize("sistema,version,estado", [
    ("windows 10", "22H2", "sin_soporte"),
    ("windows 11", "25H2", "con_soporte"),
    ("windows 11", "24H2", "no_lo_se"),     # depende de la edición
    ("windows 11", "", "no_lo_se"),
    ("ubuntu", "20.04", "sin_soporte"),
    ("debian", "12", "con_soporte"),
    ("otro", "1", "no_lo_se"),
])
def test_soporte(sistema, version, estado):
    from datetime import date
    assert soporte(sistema, version, date(2026, 12, 31))[0] == estado


def msrc(remediacion=None, nota=""):
    doc = {
        "ProductTree": {"FullProductName": [
            {"ProductID": "1", "Value": "Microsoft Edge (Chromium-based)"}]},
        "Vulnerability": [{
            "CVE": "CVE-2024-0001", "ProductStatuses": [{"ProductID": ["1"]}],
            "Remediations": [{"ProductID": ["1"], "FixedBuild": remediacion}],
            "Notes": [{"Value": nota}],
        }],
    }
    [r] = lectores.leer_msrc(doc)
    return r.tipo, r.hasta


@pytest.mark.parametrize("remediacion,nota,esperado", [
    ("124.0.2478.97", "", ("corregida", "124.0.2478.97")),
    (None, "<thead><th>Microsoft Edge Version</th></thead><td>88.0.705.63</td>",
     ("corregida", "88.0.705.63")),
    ("96.0 1954.29", "", ("corregida", "97.0.0.0")),
    (None, "This vulnerability has already been fully mitigated by Microsoft.", ("no_afecta", None)),
    (None, "", ("sin_dato", None)),
])
def test_msrc(remediacion, nota, esperado):
    assert msrc(remediacion, nota) == esperado


def test_una_descarga_cortada_se_reintenta(monkeypatch):
    class Cortada(io.BytesIO):
        def read(self, *_):
            raise http.client.IncompleteRead(b"mitad")

    respuestas = [Cortada(), io.BytesIO(b"entera")]
    monkeypatch.setattr(descargas, "_pedir", lambda url: respuestas.pop(0))
    monkeypatch.setattr(descargas.time, "sleep", lambda s: None)
    assert descargas.bajar("https://ejemplo", 100) == b"entera"
