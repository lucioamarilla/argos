"""Los programas con ramas: Zoom, TeamViewer, AnyDesk, LibreOffice, VLC, .NET, Java y Office."""
from datetime import datetime, timezone

import pytest

from app import lectores, versiones
from app.catalogo import reconocer
from app.evaluacion import FUENTES_FABRICANTE, Datos, Programa, Regla, evaluar

AHORA = datetime(2026, 12, 31, tzinfo=timezone.utc)
A, B = "CVE-2026-0001", "CVE-2026-0002"


def estado(nombre, version, *reglas, sistema="windows", origen=None):
    fuentes = {f: AHORA for lista in FUENTES_FABRICANTE.values() for f in lista} | {"kev": AHORA}
    r = evaluar(Programa(nombre, version, origen, sistema, "24.04"), Datos(list(reglas), fuentes), AHORA)
    return r.estado


def cve(vendor, product, *afectadas, plataformas=None, identificador=A):
    _, reglas = lectores.leer_cve({
        "cveMetadata": {"cveId": identificador, "state": "PUBLISHED", "datePublished": "2026-06-01"},
        "containers": {"cna": {"affected": [{
            "vendor": vendor, "product": product, "platforms": plataformas or [],
            "versions": [{"status": "affected", **v} for v in afectadas]}]}}})
    return [(r.tipo, r.paquete, r.desde, r.hasta, r.hasta_incluye) for r in reglas]


@pytest.mark.parametrize("nombre,producto", [
    ("Zoom Workplace (64-bit)", "zoom"), ("Zoom Rooms", None), ("Zoom Outlook Plugin", None),
    ("TeamViewer 15 Host", "teamviewer"), ("TeamViewer Meeting", None),
    ("LibreOffice 26.8.3.2", "libreoffice"), ("VLC media player", "vlc"),
    ("Microsoft .NET Runtime - 8.0.11 (x64)", "dotnet"),
    ("Microsoft Windows Desktop Runtime - 8.0.11 (x64)", "dotnet"),
    ("Microsoft .NET SDK 8.0.404 (x64)", None), ("Microsoft .NET Framework 4.8", None),
    ("Microsoft ASP.NET Core 8.0.11 - Shared Framework (x64)", None),
    ("Java 8 Update 511 (64-bit)", "java"), ("Java(TM) SE Development Kit 27 (64-bit)", "java"),
    ("Java Auto Updater", None), ("Eclipse Temurin JDK with Hotspot 17.0.10+7 (x64)", None),
    ("Microsoft 365 Apps for enterprise - en-us", "office"), ("Microsoft 365 - es-es", "office"),
    ("Aplicaciones de Microsoft 365 para negocios - es-es", "office"),
    ("Microsoft Office LTSC Professional Plus 2024 - es-es", "office"),
    ("Microsoft Office Hogar y Empresas 2021 - es-es", "office"),
    ("Microsoft Visio Professional 2021 - en-us", None), ("Microsoft 365 Copilot", None),
])
def test_catalogo(nombre, producto):
    que = reconocer(nombre)
    assert (que.producto if que else None) == producto


@pytest.mark.parametrize("producto,nombre,texto,esperado", [
    ("zoom", "Zoom", "6.5.10 (12704)", "6.5.10"),
    ("zoom", "Zoom", "6.5.12704", None),
    ("anydesk", "AnyDesk", "ad 9.0.4", "9.0.4"),
    ("libreoffice", "LibreOffice", "26.8.3.2", "26.8.3"),
    ("dotnet", "Microsoft .NET Runtime - 8.0.11 (x64)", "64.44.23191", "8.0.11"),
    ("dotnet", ".NET Runtime", "64.44.23191", None),
    ("java", "Java 8 Update 511", "8.0.5110.9", "8.0.511.9"),
    ("java", "Java SE", "1.8.0_511", "8.0.511.30"),
    ("java", "Java SE", "8u511-b32", "8.0.511.32"),
    ("java", "Java SE", "17.0.21+9", "17.0.21"),
    ("java", "Java SE", "cualquiera", None),
    ("office", "Microsoft 365", "16.0.4266.1001", None),
])
def test_version_instalada(producto, nombre, texto, esperado):
    assert versiones.instalada(producto, nombre, texto) == esperado


def test_cve_list():
    assert cve("Zoom Communications", "Zoom Clients", {"version": "see references"}) == [
        ("sin_dato", None, None, None, False)]
    assert cve("Zoom Communications", "Zoom Workplace", {"version": "0", "lessThan": "see references"}) == [
        ("sin_dato", None, None, None, False)]
    assert cve("Zoom Communications", "Zoom Workplace", {"version": "0", "lessThan": "7.0.4"},
               plataformas=["iOS", "Android"]) == []
    assert cve("TeamViewer", "Full Client", {"version": "14.7.0 (Linux)", "lessThan": "14.7.9 (Linux)"},
               {"version": "14.7.0 (macOS)", "lessThan": "14.7.8 (macOS)"},
               plataformas=["Windows", "Linux", "MacOS"]) == [("rango", "linux", "14.7.0", "14.7.9", False)]
    assert cve("The Document Foundation", "LibreOffice", {"version": "26.2", "lessThan": "< 26.2.7"}) == [
        ("rango", None, "26.2", "26.2.7", False)]
    assert cve("Microsoft", ".NET 9.0 runtime", {"version": "9.0.0", "lessThan": "9.0.319, 9.0.122"}) == [
        ("sin_dato", None, "9.0", None, False)]
    assert cve("Microsoft", ".NET 11.0 installed on Linux",
               {"version": "11.0.0-preview.1", "lessThan": "11.0.100-rc.3"}) == [
        ("rango", "linux", "11.0", "11.0.0", False)]
    assert cve("Oracle Corporation", "Oracle Java SE", {"version": "8u511b33"}, {"version": "8u511-perf"},
               {"version": "Oracle GraalVM for JDK:21.0.4"}, {"version": "21.0.13.0.3"}) == [
        ("rango", None, "8", "8.0.511.33", True), ("rango", None, "21", "21.0.13.0.3", True)]


def rango(identificador, producto, desde, hasta, publicada="2026-06-01", fuente="cvelist", **campos):
    return Regla(identificador, fuente, "rango", producto, desde=desde, hasta=hasta,
                 publicada=publicada, **campos)


def test_una_rama_que_el_aviso_no_nombra_solo_se_descarta_si_seguia_con_soporte():
    nvd = rango(A, "libreoffice", "26.2", "26.2.3", fuente="nvd")
    nombradas = [rango(A, "libreoffice", "26.2", "26.2.3"), rango(A, "libreoffice", "26.8", "26.8.1"), nvd]
    assert estado("LibreOffice", "26.2.2.1", *nombradas) == "desactualizado"
    assert estado("LibreOffice", "26.2.3.2", *nombradas) == "sin_fallas_conocidas"
    assert estado("LibreOffice", "25.8.9.1", *nombradas) == "no_lo_se"
    # El segundo aviso es solo de la 26.8, y el mismo día otro nombra la 26.2: sigue viva.
    assert estado("LibreOffice", "26.2.3.2", *nombradas, rango(B, "libreoffice", "26.8", "26.8.2")) \
        == "sin_fallas_conocidas"
    assert estado("LibreOffice", "26.2.3.2", *nombradas,
                  rango(B, "libreoffice", "26.8", "26.8.2", "2026-09-01")) == "no_lo_se"


def test_un_cve_viejo_publicado_tarde_no_revive_una_rama():
    reglas = [rango("CVE-2021-0001", "libreoffice", "7.1", "7.1.3", "2026-12-17"),
              rango(A, "libreoffice", "26.2", "26.2.3"), rango(A, "libreoffice", "26.2", "26.2.3", fuente="nvd")]
    assert estado("LibreOffice", "7.1.5.2", *reglas) == "no_lo_se"


def test_lo_de_otro_sistema_no_afecta():
    reglas = [rango(A, "zoom", None, "7.1.5", paquete="windows", fuente=f) for f in ("cvelist", "nvd", "zoom")]
    assert estado("Zoom", "7.1.4", *reglas) == "desactualizado"
    assert estado("zoom", "7.1.4", *reglas, sistema="ubuntu", origen="fabricante") == "sin_fallas_conocidas"


def test_sin_los_datos_de_todas_sus_fuentes_no_dice_que_esta_bien():
    assert estado("VLC media player", "3.0.24", rango(A, "vlc", None, "3.0.22")) == "no_lo_se"


PAGINA_OFFICE = """
<h2 id="a">December 8, 2026</h2><p>Current Channel: Version 2611 (Build 20625.20206)<br>
Monthly Enterprise Channel: Version 2611 (Build 20625.20204)<br>
Office LTSC 2021 Volume Licensed: Version 2108 (Build 14334.21116)</p><a>CVE-2026-0001</a>
<h2 id="b">April 08, 2026</h2><p>Current Channel: Version 2603 (Build 19822.20100)<br>
Office LTSC 2021 Volume Licensed: Version 2108 (Build 14332.20900)</p><a>CVE-2026-0002</a>
"""


@pytest.mark.parametrize("version,esperado", [
    ("16.0.20625.20206", "sin_fallas_conocidas"),
    ("16.0.20625.20204", "sin_fallas_conocidas"),
    ("16.0.20625.20205", "no_lo_se"),           # entre la corrección de un canal y la de otro
    ("16.0.20625.20100", "desactualizado"),
    ("16.0.19822.20100", "desactualizado"),     # línea que ya no recibe correcciones
    ("16.0.20700.20000", "no_lo_se"),           # Microsoft nunca la nombró
    ("16.0.14334.21116", "sin_fallas_conocidas"),
    ("16.0.14332.20900", "desactualizado"),
])
def test_office(version, esperado):
    assert estado("Microsoft 365 - es-es", version, *lectores.leer_office(PAGINA_OFFICE)) == esperado


def test_office_sin_soporte_no_esta_bien():
    reglas = lectores.leer_office(PAGINA_OFFICE)
    assert estado("Microsoft Office Professional Plus 2021 - es-es", "16.0.14334.21116", *reglas) == "no_lo_se"
    assert estado("Microsoft 365 - es-es", "16.0.20625.20206", *reglas, sistema="ubuntu") == "no_lo_se"


def test_dotnet_la_version_publicada_completa_un_aviso_que_solo_nombra_el_sdk():
    publicadas = lectores.leer_dotnet({"releases": [
        {"release-date": "2026-09-08", "runtime": {"version": "10.0.13"}, "cve-list": [{"cve-id": A}, {"cve-id": B}]}]})
    aviso = Regla(A, "cvelist", "sin_dato", "dotnet", desde="10.0", publicada="2026-09-08")
    assert estado(".NET Runtime", "10.0.13", aviso, *publicadas) == "sin_fallas_conocidas"
    assert estado(".NET Runtime", "10.0.12", aviso, *publicadas) == "no_lo_se"


def boletin(*lineas):
    cuerpo = "".join(f"<p>{x}</p>" for x in lineas)
    return lectores.leer_zoom(f"<p>CVE-2026-0001</p><h3>Affected Products:</h3>{cuerpo}"
                              "<p>Source:</p><p>x</p><p>10/14/2026</p><p>10/13/2026</p>")


def test_boletin_de_zoom():
    def corto(reglas):
        return [(r.tipo, r.paquete, r.desde, r.hasta) for r in reglas]

    assert corto(boletin(
        "Zoom Workplace for Windows starting on version 7.0.0 and before version 7.2.0 and 7.1.9 in their respective branches",
        "Zoom Rooms for Windows before version 7.3.0", "Zoom Workplace VDI Client for Windows before version 7.4.0")) == [
        ("rango", "windows", "7.0.0", "7.1.9"), ("rango", "windows", "7.2.0", "7.2.0"),
        ("no_afecta", "linux", None, None)]
    assert corto(boletin("Zoom Workplace for Windows before version 6.3.12 (except 6.2.15)")) == [
        ("sin_dato", "windows", None, None), ("no_afecta", "linux", None, None)]
    with pytest.raises(ValueError):
        lectores.leer_zoom("<p>otra cosa</p>")
