from datetime import datetime, timedelta, timezone

import pytest

from app.catalogo import reconocer
from app.evaluacion import Datos, Programa, Regla, evaluar, juzgar_cve, peor

AHORA = datetime(2026, 12, 31, tzinfo=timezone.utc)
CVE = "CVE-2024-0001"


def datos(*reglas, kev=(), edad=timedelta(hours=1)):
    fuentes = {f: AHORA - edad for f in
               ("cvelist", "nvd", "msrc", "mozilla", "ubuntu", "debian", "kev")}
    return Datos(list(reglas), fuentes, set(kev))


def chrome(version, **campos):
    return Programa("Google Chrome", version, sistema="windows", **campos)


REGLA = Regla(CVE, "cvelist", "rango", "chrome", hasta="124.0.6367.201")


@pytest.mark.parametrize("version,estado", [
    ("124.0.6367.200", "desactualizado"),
    ("124.0.6367.201", "sin_fallas_conocidas"),
    ("", "no_lo_se"),
    ("124", "no_lo_se"),
    ("ilegible", "no_lo_se"),
])
def test_estados(version, estado):
    assert evaluar(chrome(version), datos(REGLA), AHORA).estado == estado


def test_se_cita_al_fabricante_antes_que_a_nvd():
    respaldo = Regla(CVE, "nvd", "rango", "chrome", hasta="124.0.6367.201")
    r = evaluar(chrome("1.0.0.0"), datos(respaldo, REGLA), AHORA)
    assert r.fallas[0].fuente == "cvelist"


def test_en_kev_es_alerta():
    r = evaluar(chrome("1.0.0.0"), datos(REGLA, kev=[CVE]), AHORA)
    assert r.estado == "alerta" and r.fallas[0].corrige == "124.0.6367.201"


@pytest.mark.parametrize("edad", [timedelta(days=10), None])
def test_fuente_vieja_o_nunca_sincronizada_no_dice_que_esta_bien(edad):
    d = datos(REGLA)
    d.fuentes["cvelist"] = None if edad is None else AHORA - edad
    assert evaluar(chrome("999.0.0.0"), d, AHORA).estado == "no_lo_se"


def test_fuente_vieja_igual_avisa_lo_que_sabe():
    r = evaluar(chrome("1.0.0.0"), datos(REGLA, edad=timedelta(days=10)), AHORA)
    assert r.estado == "desactualizado"


def test_sin_datos_del_programa_no_esta_bien():
    assert evaluar(chrome("999.0.0.0"), datos(), AHORA).estado == "no_lo_se"


def test_programa_no_reconocido():
    r = evaluar(Programa("Chrome Remote Desktop", "1.0"), datos(REGLA), AHORA)
    assert r.estado == "no_lo_se" and r.producto is None


def test_version_exacta_no_descarta_las_anteriores():
    d = datos(Regla(CVE, "cvelist", "exacta", "7zip", desde="24.06"))
    r = evaluar(Programa("7-Zip", "24.05", sistema="windows"), d, AHORA)
    assert r.estado == "no_lo_se" and r.inciertas == [CVE]


def test_reader_un_tope_clasico_no_descarta_la_rama_continua():
    regla = Regla(CVE, "cvelist", "rango", "reader", hasta="20.005.30514", hasta_incluye=True)
    programa = Programa("Adobe Acrobat Reader", "23.003.20284", sistema="windows")
    assert evaluar(programa, datos(regla), AHORA).estado == "no_lo_se"


def firefox_esr(version):
    return Programa("Mozilla Firefox ESR", version, sistema="windows")


def test_esr_sin_soporte_no_se_da_por_buena():
    def moz(cve, rama, v, fecha):
        return Regla(cve, "mozilla", "corregida", "firefox", paquete=rama, hasta=v, publicada=fecha)

    d = datos(
        moz("CVE-2023-0001", "esr", "102.15", "2023-08-29"),
        moz("CVE-2026-0001", "release", "160", "2026-10-01"),
        moz("CVE-2026-0001", "esr", "153.5", "2026-10-01"),
    )
    assert evaluar(firefox_esr("102.15.0"), d, AHORA).estado == "no_lo_se"
    assert evaluar(firefox_esr("153.5.0"), d, AHORA).estado == "sin_fallas_conocidas"


def test_distro_sin_origen_o_sin_datos_de_la_version():
    d = datos(Regla(CVE, "debian", "sin_corregir", "7zip", paquete="7zip", ecosistema="debian:12"))
    sin_origen = Programa("7zip", "22.01", None, "debian", "12")
    otra = Programa("7zip", "22.01", "distro", "debian", "10")
    assert evaluar(sin_origen, d, AHORA).estado == "no_lo_se"
    assert evaluar(otra, d, AHORA).estado == "no_lo_se"


def test_el_peor_estado_de_la_pc():
    assert peor(["sin_fallas_conocidas", "no_lo_se", "desactualizado"]) == "desactualizado"
    assert peor(["sin_fallas_conocidas", "no_lo_se"]) == "no_lo_se"
    assert peor([]) == "no_lo_se"


def test_catalogo():
    assert reconocer("Mozilla Firefox (x64 es-AR)").producto == "firefox"
    assert reconocer("7-Zip 24.09 (x64)").producto == "7zip"
    assert reconocer("Microsoft Edge WebView2 Runtime") is None


@pytest.mark.parametrize("sistema, version_so, publicada", [
    ("ubuntu", "20.04", "2026-12-01"),    # sin soporte, aunque haya avisos recientes
    ("ubuntu", "22.04", "2023-09-11"),    # con soporte, pero el paquete dejó de tener avisos
])
def test_una_distro_que_dejo_de_avisar_no_dice_que_esta_bien(sistema, version_so, publicada):
    d = datos(Regla(CVE, "ubuntu", "corregida", "firefox", paquete="firefox",
                    ecosistema=f"{sistema}:{version_so}", hasta="100", publicada=publicada))
    nueva = Programa("firefox", "136.0", "distro", sistema, version_so)
    assert evaluar(nueva, d, AHORA).estado == "no_lo_se"
    # Lo que sí se sabe que le falta se sigue avisando.
    vieja = Programa("firefox", "99.0", "distro", sistema, version_so)
    assert evaluar(vieja, d, AHORA).estado == "desactualizado"


@pytest.mark.parametrize("nombre, sistema, version_so, fuente, paquete_con_avisos", [
    # Debian estable solo publica avisos de firefox-esr; Ubuntu, solo de firefox.
    ("firefox", "debian", "12", "debian", "firefox-esr"),
    ("firefox-esr", "ubuntu", "22.04", "ubuntu", "firefox"),
])
def test_un_paquete_sin_ningun_aviso_no_dice_que_esta_bien(
        nombre, sistema, version_so, fuente, paquete_con_avisos):
    d = datos(Regla(CVE, fuente, "sin_corregir", "firefox", paquete=paquete_con_avisos,
                    ecosistema=f"{sistema}:{version_so}"))
    programa = Programa(nombre, "0.1-1", "distro", sistema, version_so)
    assert evaluar(programa, d, AHORA).estado == "no_lo_se"


def test_un_cve_de_chrome_sin_respuesta_de_microsoft_no_descarta_a_edge():
    edge = Programa("Microsoft Edge", "150.0.0.0", sistema="windows")
    d = datos(REGLA, Regla("CVE-2024-0002", "msrc", "corregida", "edge", hasta="140.0.0.0"))
    assert juzgar_cve(edge, evaluar(edge, d, AHORA), d, CVE, AHORA) == "no_lo_se"


def test_un_cve_que_nvd_solo_le_adjudica_a_chrome_no_alcanza_a_edge():
    edge = Programa("Microsoft Edge", "150.0.0.0", sistema="windows")
    d = datos(Regla(CVE, "nvd", "rango", "chrome", hasta="124.0.6367.201"),
              Regla("CVE-2024-0002", "msrc", "corregida", "edge", hasta="140.0.0.0"))
    assert juzgar_cve(edge, evaluar(edge, d, AHORA), d, CVE, AHORA) is None
