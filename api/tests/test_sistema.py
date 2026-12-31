from datetime import datetime, timezone

import pytest
from sqlalchemy import text

from app import lectores, sistema, versiones
from app.db import CENTRAL
from app.evaluacion import Programa, Datos, evaluar
from app.sistema import Maquina

AHORA = datetime.now(timezone.utc)


@pytest.mark.parametrize("a, b, esperado", [
    ("1.0-1", "1.0-1", 0), ("1.9-1", "1.10-1", -1), ("1:1.0-1", "2.0-1", 1),
    ("1.0~rc1-1", "1.0-1", -1), ("1.0^git1-1", "1.0-1", 1), ("1.0^git1-1", "1.0.1-1", -1),
    ("3.2.2-6.el9_5", "3.2.2-6.el9_5.1", -1), ("2.0a-1", "2.0.1-1", -1),
    ("1.0-1.el9", "0:1.0-1.el9", 0),
])
def test_orden_de_rpm(a, b, esperado):
    assert versiones.comparar_rpm(a, b) == esperado
    assert versiones.comparar_rpm(b, a) == -esperado


@pytest.fixture
def central(conectar):
    """Avisos inventados en una transacción que se deshace."""
    c = conectar(CENTRAL, "sync")
    for f in ("ubuntu", "debian", "redhat", "msrc"):
        c.execute(text(
            "INSERT INTO fuentes (fuente_id, nombre, ultimo_exito) VALUES (:f, 'x', now()) "
            "ON CONFLICT (fuente_id) DO UPDATE SET ultimo_exito = now()"), {"f": f})
    c.execute(text("DELETE FROM avisos_paquetes"))
    c.execute(text("DELETE FROM parches_windows"))
    c.execute(text("DELETE FROM kev"))
    for f, e, p, cve, corregida in (
        ("ubuntu", "ubuntu:24.04", "bash", "CVE-2099-0001", "5.2-2"),
        ("ubuntu", "ubuntu:24.04", "linux-hwe-7.0", "CVE-2099-0002", "7.0.0-44.44"),
        ("debian", "debian:12", "openssl", "CVE-2099-0003", None),
        ("debian", "debian:12", "openssl", "CVE-2099-0004", "0"),
        ("redhat", "rhel:9", "openssl", "CVE-2099-0005", "1:3.2.2-6.el9_5.1"),
    ):
        c.execute(text("INSERT INTO avisos_paquetes VALUES (:f, :e, :p, :c, :v, NULL)"),
                  {"f": f, "e": e, "p": p, "c": cve, "v": corregida})
    return c


def uno(central, *args, **kwargs):
    return sistema.evaluar_sistemas(central, [Maquina(*args, **kwargs)], AHORA)[0]


def test_paquete_viejo_y_al_dia(central):
    r = uno(central, "ubuntu", "24.04", paquetes=(("bash", "5.2-1"),))
    assert r.estado == "desactualizado" and r.fallas["CVE-2099-0001"].corrige == "5.2-2"
    assert uno(central, "ubuntu", "24.04", paquetes=(("bash", "5.2-2"),)).estado == "sin_fallas_conocidas"


def test_kernel_corregido_instalado_pero_sin_reiniciar(central):
    paquetes = (("linux-signed-hwe-7.0", "7.0.0-43.43+1"), ("linux-hwe-7.0", "7.0.0-44.44"),
                ("linux-hwe-7.0", "7.0.0-43.43"))
    r = uno(central, "ubuntu", "24.04", kernel_paquete="7.0.0-43.43", paquetes=paquetes)
    assert r.reiniciar and "CVE-2099-0002" in r.fallas
    al_dia = uno(central, "ubuntu", "24.04", kernel_paquete="7.0.0-44.44", paquetes=paquetes)
    assert al_dia.estado == "sin_fallas_conocidas" and not al_dia.reiniciar


def test_sin_saber_el_kernel_en_uso_no_queda_en_verde(central):
    r = uno(central, "ubuntu", "24.04", paquetes=(("linux-hwe-7.0", "7.0.0-44.44"),))
    assert r.estado == "no_lo_se"


def test_sin_correccion_publicada_sigue_siendo_una_falla(central):
    r = uno(central, "debian", "12", paquetes=(("openssl", "3.0-1"),))
    assert r.estado == "desactualizado" and list(r.fallas) == ["CVE-2099-0003"]


def test_red_hat_al_dia_igual_es_no_lo_se(central):
    viejo = uno(central, "rhel", "9.4", paquetes=(("openssl", "1:3.2.2-6.el9_5"),))
    assert viejo.estado == "desactualizado"
    nuevo = uno(central, "rhel", "9.4", paquetes=(("openssl", "1:3.2.2-6.el9_5.1"),))
    assert nuevo.estado == "no_lo_se" and not nuevo.fallas


@pytest.mark.parametrize("maquina", [
    Maquina("ubuntu", "24.04"), Maquina("ubuntu", "20.04", paquetes=(("bash", "1"),)),
    Maquina("debian", "13", paquetes=(("bash", "1"),)), Maquina("windows 11", "25H2"),
    Maquina("windows 11", "25H2", compilacion="10.0.26200.1"), Maquina("macos", "15"),
])
def test_sin_datos_es_no_lo_se(central, maquina):
    (r,) = sistema.evaluar_sistemas(central, [maquina], AHORA)
    assert r.estado == "no_lo_se" and r.motivos


def test_windows_por_numero_de_revision(central):
    central.execute(text(
        "INSERT INTO parches_windows VALUES ('x', 'CVE-2099-0006', 'windows', 26100, 500, current_date)"))
    assert uno(central, "windows 11", "24H2", "10.0.26100.499").estado == "desactualizado"
    assert uno(central, "windows 11", "24H2", "10.0.26100.500").estado == "sin_fallas_conocidas"


def test_msrc_se_queda_con_la_revision_mas_alta():
    doc = {
        "ProductTree": {"FullProductName": [
            {"ProductID": "1", "Value": "Windows 11 Version 24H2 for x64-based Systems"},
            {"ProductID": "2", "Value": "Windows Server 2025"}]},
        "Vulnerability": [{"CVE": "CVE-2099-0007", "Remediations": [
            {"ProductID": ["1", "2"], "FixedBuild": "10.0.26100.900"},
            {"ProductID": ["1"], "FixedBuild": "10.0.26100.800"}]}],
    }
    assert sorted((p["producto"], p["revision"]) for p in lectores.leer_msrc_windows(doc)) == [
        ("windows", 900), ("windows server", 900)]


def test_nginx_un_tramo_por_rama_corregida():
    registro = {
        "cveMetadata": {"cveId": "CVE-2025-23419", "state": "PUBLISHED"},
        "containers": {"cna": {"affected": [{
            "vendor": "F5", "product": "NGINX Open Source", "versions": [{
                "status": "affected", "version": "1.11.4", "lessThan": "*",
                "changes": [{"at": "1.27.4", "status": "unaffected"},
                            {"at": "1.26.3", "status": "unaffected"}]}]}]}},
    }
    _, reglas = lectores.leer_cve(registro)
    assert [(r.desde, r.hasta) for r in reglas] == [("1.11.4", "1.26.3"), ("1.27.0", "1.27.4")]


def test_office_sin_soporte_se_avisa():
    r = evaluar(Programa("Microsoft Office Profesional Plus 2016", "16.0", sistema="windows"),
                Datos([], {}), AHORA)
    assert r.estado == "no_lo_se" and "terminó su soporte" in r.motivos[0]


def test_correccion_solo_de_ubuntu_pro_no_es_actualizable(central):
    central.execute(text("INSERT INTO avisos_paquetes VALUES "
                         "('ubuntu', 'ubuntu:24.04', 'ansible', 'CVE-2099-0008', '1.0-1+esm1', NULL)"))
    f = uno(central, "ubuntu", "24.04", paquetes=(("ansible", "1.0-1"),)).fallas["CVE-2099-0008"]
    assert f.requiere_pro and not f.actualizable
