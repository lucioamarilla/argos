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


def reconocer(nombre: str | None) -> Reconocido | None:
    if not nombre or len(nombre) > 200:
        return None
    limpio = " ".join(nombre.lower().split())
    if limpio not in _INDICE:
        limpio = _VERSION_FINAL.sub("", _ARQUITECTURA.sub("", limpio)).strip()
        # El instalador de Windows se llama "PostgreSQL 17".
        limpio = re.sub(r"^postgresql \d+$", "postgresql", limpio)
    producto = _INDICE.get(limpio)
    if producto is None:
        return None
    return Reconocido(producto, _PAQUETE.get(limpio), esr="esr" in limpio)
