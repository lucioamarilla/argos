"""Lectura y comparación de versiones. Nunca se comparan como texto.

Si una versión no se puede leer, el resultado es None ("no lo sé").
"""
import re
from functools import lru_cache

LARGO_MAXIMO = 100

_NUMERICA = re.compile(r"\d{1,10}(\.\d{1,10}){0,4}")
_PARENTESIS = re.compile(r"\s*\((x64|x86|arm64|64-bit|32-bit)[^)]*\)\s*$", re.I)


@lru_cache(maxsize=50_000)
def numerica(texto: str | None, segmentos_minimos: int = 1) -> tuple[int, ...] | None:
    """'124.0.6367.201' -> (124, 0, 6367, 201, 0). None si no es una versión completa."""
    if not texto or len(texto) > LARGO_MAXIMO:
        return None
    limpio = _PARENTESIS.sub("", texto.strip())
    if not _NUMERICA.fullmatch(limpio):
        return None
    partes = [int(p) for p in limpio.split(".")]
    if len(partes) < segmentos_minimos:
        return None
    return tuple(partes + [0] * (5 - len(partes)))


def java(texto: str | None) -> str | None:
    """Lleva cualquier forma de Oracle a números: '8u511-b32' -> '8.0.511.32'.

    Windows registra el 8u511 como 8.0.5110.9 (la actualización por diez y la compilación).
    """
    t = (texto or "").strip().lower()
    if m := re.fullmatch(r"(?:1\.)?([5-8])(?:\.0)?(?:u|_|\.0_)(\d{1,4})(?:-?b(\d{1,3}))?", t):
        # Sin compilación es la versión general; las de parche empiezan en b31.
        return f"{m[1]}.0.{int(m[2])}.{int(m[3] or 30)}"
    if m := re.fullmatch(r"([5-8])\.0\.(\d{2,5})0(?:\.(\d{1,4}))?", t):
        return f"{m[1]}.0.{int(m[2])}.{int(m[3] or 0)}"
    if m := re.fullmatch(r"((?:9|[1-9]\d)(?:\.\d{1,5}){0,4})(?:\+\d{1,4})?", t):
        return m[1]
    return None


def instalada(producto: str, nombre: str, texto: str) -> str | None:
    """La versión instalada en la forma en que la escriben los avisos. None si no se sabe."""
    t = texto.strip()
    if producto == "zoom":
        t = re.sub(r"\s*\(\d{1,8}\)$", "", t)
        # El instalador MSI registra "6.5.12704": falta el tercer número, no se puede comparar.
        m = re.fullmatch(r"\d+\.\d+\.(\d+)(\.\d+)?", t)
        return t if m and int(m[1]) < 1000 else None
    if producto == "anydesk":
        return re.sub(r"^ad(?:_msi)?\s+", "", t, flags=re.I)
    if producto == "libreoffice":
        return ".".join(t.split(".")[:3])       # el cuarto número es la prueba previa
    if producto == "dotnet":
        # Algunos componentes registran "64.44.23191"; el nombre trae la versión de verdad.
        if m := re.search(r"\b(\d{1,2}\.\d{1,2}\.\d{1,3})\b", nombre):
            return m[1]
        m = re.fullmatch(r"(\d{1,2})\.\d\.(\d{1,2})(\.\d+)?", t)
        return t if m and int(m[1]) < 40 else None
    if producto == "java":
        return java(t)
    if producto == "office":
        return t if re.fullmatch(r"16\.0\.\d{5}\.\d{4,5}", t) else None
    return t


# Orden de dpkg: https://www.debian.org/doc/debian-policy/ch-controlfields.html#version
_DPKG = re.compile(r"(?:(\d{1,9}):)?(\d[A-Za-z0-9.+~:-]*?)(?:-([A-Za-z0-9+.~]+))?")


def partes_dpkg(texto: str | None) -> tuple[int, str, str] | None:
    if not texto or len(texto) > LARGO_MAXIMO:
        return None
    m = _DPKG.fullmatch(texto.strip())
    if not m:
        return None
    return int(m[1] or 0), m[2], m[3] or "0"


def _orden(c: str) -> int:
    if c == "~":
        return -1
    if not c or c.isdigit():
        return 0
    return ord(c) if c.isalpha() else ord(c) + 256


def _comparar_tramo(a: str, b: str) -> int:
    i = j = 0
    while i < len(a) or j < len(b):
        while (i < len(a) and not a[i].isdigit()) or (j < len(b) and not b[j].isdigit()):
            x = _orden(a[i]) if i < len(a) else 0
            y = _orden(b[j]) if j < len(b) else 0
            if x != y:
                return -1 if x < y else 1
            i += 1
            j += 1
        ini_a, ini_b = i, j
        while i < len(a) and a[i].isdigit():
            i += 1
        while j < len(b) and b[j].isdigit():
            j += 1
        x, y = int(a[ini_a:i] or 0), int(b[ini_b:j] or 0)
        if x != y:
            return -1 if x < y else 1
    return 0


def comparar_dpkg(a: str, b: str) -> int | None:
    """-1, 0 o 1. None si alguna no es una versión de paquete válida."""
    x, y = partes_dpkg(a), partes_dpkg(b)
    if x is None or y is None:
        return None
    if x[0] != y[0]:
        return -1 if x[0] < y[0] else 1
    return _comparar_tramo(x[1], y[1]) or _comparar_tramo(x[2], y[2])


# Orden de rpm (rpmvercmp). No es el de dpkg: acá los números le ganan a las letras
# y los separadores no cuentan.
_RPM = re.compile(r"(?:(\d{1,9}):)?([A-Za-z0-9._+~^]+)(?:-([A-Za-z0-9._+~^]+))?")
_TROZO = re.compile(r"\d+|[A-Za-z]+|~|\^")


def _comparar_rpm_tramo(a: str, b: str) -> int:
    x, y = _TROZO.findall(a), _TROZO.findall(b)
    for i in range(max(len(x), len(y))):
        p = x[i] if i < len(x) else None
        q = y[i] if i < len(y) else None
        if p == q:
            continue
        # "~" va antes que todo, incluso que terminar.
        if p == "~" or q == "~":
            return -1 if p == "~" else 1
        # "^" va después de terminar, pero antes que cualquier otra cosa.
        if p == "^" or q == "^":
            if p is None:
                return -1
            if q is None:
                return 1
            return -1 if p == "^" else 1
        if p is None or q is None:
            return -1 if p is None else 1
        if p.isdigit() != q.isdigit():
            return 1 if p.isdigit() else -1
        if p.isdigit():
            p, q = int(p), int(q)
        if p != q:
            return -1 if p < q else 1
    return 0


def comparar_rpm(a: str, b: str) -> int | None:
    """-1, 0 o 1. None si alguna no es una versión de paquete válida."""
    if not a or not b or len(a) > LARGO_MAXIMO or len(b) > LARGO_MAXIMO:
        return None
    x, y = _RPM.fullmatch(a.strip()), _RPM.fullmatch(b.strip())
    if not x or not y:
        return None
    epoca = int(x[1] or 0), int(y[1] or 0)
    if epoca[0] != epoca[1]:
        return -1 if epoca[0] < epoca[1] else 1
    return _comparar_rpm_tramo(x[2], y[2]) or _comparar_rpm_tramo(x[3] or "", y[3] or "")
