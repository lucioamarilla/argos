"""Catálogo de alias. Lo que no está acá es "no reconocido" y se muestra."""
import re
from dataclasses import dataclass


@dataclass(frozen=True)
class Reconocido:
    producto: str            # chrome, edge, firefox, 7zip, reader
    paquete: str | None = None   # paquete fuente, si se instaló desde la distribución
    esr: bool = False


PRODUCTOS = {
    "chrome": "Google Chrome",
    "edge": "Microsoft Edge",
    "firefox": "Mozilla Firefox",
    "7zip": "7-Zip",
    "reader": "Adobe Acrobat Reader",
    "thunderbird": "Mozilla Thunderbird",
    "postgresql": "PostgreSQL",
    "apache": "Apache HTTP Server",
    "nginx": "NGINX",
    "winrar": "WinRAR",
    "notepad": "Notepad++",
    "zoom": "Zoom Workplace",
    "teamviewer": "TeamViewer",
    "anydesk": "AnyDesk",
    "libreoffice": "LibreOffice",
    "vlc": "VLC media player",
    "dotnet": ".NET Runtime",
    "java": "Oracle Java SE",
    "office": "Microsoft 365 y Office",
}

# Coincidencia exacta sobre el nombre normalizado. Nada de "contiene": "Chrome
# Remote Desktop" o "Edge WebView2" no son Chrome ni Edge.
_ALIAS = {
    "chrome": ["google chrome", "google-chrome", "google-chrome-stable", "chrome"],
    "edge": ["microsoft edge", "microsoft-edge", "microsoft-edge-stable", "edge"],
    "firefox": ["mozilla firefox", "firefox", "mozilla firefox esr", "firefox esr",
                "firefox-esr"],
    "7zip": ["7-zip", "7zip", "7 zip", "p7zip", "p7zip-full", "p7zip-rar", "7zip-standalone"],
    "reader": ["adobe acrobat reader", "adobe acrobat reader dc", "adobe reader",
               "acrobat reader", "acrobat reader dc", "adobe acrobat (64-bit)",
               "adobe acrobat reader (64-bit)"],
    "thunderbird": ["mozilla thunderbird", "thunderbird", "mozilla thunderbird esr"],
    "postgresql": ["postgresql", "postgresql server"],
    "apache": ["apache http server", "apache httpd"],
    "nginx": ["nginx", "nginx open source"],
    "winrar": ["winrar"],
    "notepad": ["notepad++"],
    "zoom": ["zoom", "zoom workplace", "zoom(64bit)", "zoom(32bit)", "zoom client for meetings",
             "zoom desktop client"],
    "teamviewer": ["teamviewer", "teamviewer host", "teamviewer full client"],
    "anydesk": ["anydesk", "anydeskmsi", "anydesk msi"],
    "libreoffice": ["libreoffice", "the document foundation libreoffice"],
    "vlc": ["vlc media player", "vlc"],
    # El SDK y ASP.NET Core numeran distinto y tienen fallas propias: no son el runtime.
    "dotnet": ["microsoft .net runtime", "microsoft .net core runtime", ".net runtime",
               "microsoft windows desktop runtime", "dotnet runtime"],
    # Solo el de Oracle: "OpenJDK" o "Temurin" son de otros fabricantes.
    "java": ["java se", "oracle java", "oracle java se", "oracle jdk", "oracle jre",
             "java(tm) se development kit", "java se development kit",
             "java(tm) se runtime environment", "java se runtime environment"],
}
_PAQUETE = {
    "firefox": "firefox", "firefox-esr": "firefox-esr",
    "7zip": "7zip", "7zip-standalone": "7zip",
    "p7zip": "p7zip", "p7zip-full": "p7zip", "p7zip-rar": "p7zip",
}
_INDICE = {alias: producto for producto, lista in _ALIAS.items() for alias in lista}

# "(x64 es-AR)", "24.09 (x64)", " 2020" al final: no cambian qué programa es.
_ARQUITECTURA = re.compile(r"\s*\((x64|x86|arm64|64-bit|32-bit)(\s+(x64|x86|[a-z]{2}(-[a-z]{2})?))?\)", re.I)
_VERSION_FINAL = re.compile(r"\s+\d+(\.\d+)+$")
# "Java 8 Update 511", "Java(TM) SE Development Kit 27".
_JAVA = re.compile(r"(java(?:\(tm\))?(?: se (?:development kit|runtime environment))?) \d{1,2}(?: update \d{1,4})?")
_IDIOMA = r"(?: - [a-z]{2,3}(?:-[a-z0-9]{2,8}){1,2})?"
# El nombre completo, en el idioma en que se instaló. Visio, Project y Copilot no entran.
_OFFICE = re.compile(
    r"(?:microsoft 365(?: apps)?(?: (?:for|para) [a-záéíóúñ ]{4,40})?"
    r"|aplicaciones de microsoft 365(?: para [a-záéíóúñ ]{4,40})?"
    r"|microsoft office 365(?: proplus)?"
    r"|microsoft office(?: ltsc)?(?: [a-záéíóúñ]+){0,6} (?:2019|2021|2024))" + _IDIOMA)


def reconocer(nombre: str | None) -> Reconocido | None:
    if not nombre or len(nombre) > 200:
        return None
    limpio = " ".join(nombre.lower().split())
    if limpio not in _INDICE:
        limpio = _VERSION_FINAL.sub("", _ARQUITECTURA.sub("", limpio)).strip()
        # El instalador de Windows se llama "PostgreSQL 17".
        limpio = re.sub(r"^postgresql \d+$", "postgresql", limpio)
        limpio = re.sub(r"^teamviewer \d+( host)?$", r"teamviewer\1", limpio)
        limpio = limpio.removesuffix(" -")      # "Microsoft .NET Runtime - 8.0.11 (x64)"
        if m := _JAVA.fullmatch(limpio):
            limpio = "java se" if m[1] in ("java", "java(tm)") else m[1]
        elif _OFFICE.fullmatch(limpio):
            return Reconocido("office")
    producto = _INDICE.get(limpio)
    if producto is None:
        return None
    return Reconocido(producto, _PAQUETE.get(limpio), esr="esr" in limpio)
