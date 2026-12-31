"""Convierte lo que publica cada fuente en reglas. No toca la red ni la base."""
import re
from datetime import datetime

from app.evaluacion import Regla

_CVE = re.compile(r"CVE-\d{4}-\d{4,7}")
_NO_ES_VERSION = {"", "0", "*", "-", "n/a", "unspecified", "unknown"}


def es_cve(texto) -> bool:
    return isinstance(texto, str) and bool(_CVE.fullmatch(texto))


def _texto(valor, largo: int = 100) -> str | None:
    if not isinstance(valor, str) or len(valor) > largo:
        return None
    return valor.strip()


def _version(valor) -> str | None:
    """La versión sin aclaraciones como '(x64)'. None si no dice nada."""
    t = _texto(valor)
    if t is None:
        return None
    t = re.sub(r"\s*\(.*\)$", "", t)
    return None if t.lower() in _NO_ES_VERSION else t


# ---------- CVE List (formato CVE JSON 5) ----------

def _producto_cve(vendor: str, product: str) -> str | None:
    vendor, product = vendor.lower().strip(), product.lower().strip()
    if vendor == "google" and product in ("chrome", "google chrome"):
        return "chrome"
    if product in ("7-zip", "7zip"):
        return "7zip"
    if vendor == "adobe" and (product.startswith("acrobat reader")
                              or product.startswith("acrobat and reader")):
        return "reader"
    return None


def _reglas_de_version(v: dict, cve: str, producto: str, publicada) -> Regla:
    def regla(tipo, **campos):
        return Regla(cve, "cvelist", tipo, producto, publicada=publicada, **campos)

    version = _version(v.get("version"))
    menor, hasta = _version(v.get("lessThan")), _version(v.get("lessThanOrEqual"))
    if menor or hasta:
        tope = menor or hasta
        # Chrome publica version == lessThan: es "todo lo anterior".
        desde = version if version != tope else None
        if desde and not re.fullmatch(r"[\d.]+", desde):
            desde = None
        return regla("rango", desde=desde, hasta=tope, hasta_incluye=menor is None)
    if version:
        if m := re.fullmatch(r"(?:prior to|before|<)\s*([\d.]+)", version, re.I):
            return regla("rango", hasta=m[1])
        if re.fullmatch(r"[\d.]+", version):
            return regla("exacta", desde=version)
    return regla("sin_dato")


def leer_cve(registro: dict) -> tuple[str | None, list[Regla]]:
    """(cve_id, reglas) de un registro. Sin reglas si no es de nuestros productos."""
    meta = registro.get("cveMetadata") or {}
    cve = meta.get("cveId")
    if not es_cve(cve):
        return None, []
    if meta.get("state") != "PUBLISHED":
        return cve, []
    publicada = (_texto(meta.get("datePublished"), 40) or "")[:10] or None
    contenedores = registro.get("containers") or {}
    reglas: list[Regla] = []
    for contenedor in [contenedores.get("cna") or {}, *(contenedores.get("adp") or [])]:
        for afectado in contenedor.get("affected") or []:
            producto = _producto_cve(
                str(afectado.get("vendor", "")), str(afectado.get("product", ""))
            )
            if producto is None:
                continue
            nuevas = [
                _reglas_de_version(v, cve, producto, publicada)
                for v in afectado.get("versions") or []
                if v.get("status") == "affected"
            ]
            reglas += nuevas or [Regla(cve, "cvelist", "sin_dato", producto, publicada=publicada)]
    return cve, list(dict.fromkeys(reglas))


_CWE = re.compile(r"CWE-\d{1,5}")


def leer_detalle(registro: dict) -> dict | None:
    """Descripción, CWE y gravedad de un registro publicado. Lo que no está queda vacío."""
    meta = registro.get("cveMetadata") or {}
    if not es_cve(meta.get("cveId")) or meta.get("state") != "PUBLISHED":
        return None
    contenedores = registro.get("containers") or {}
    todos = [contenedores.get("cna") or {}, *(contenedores.get("adp") or [])]
    descripcion = next(
        (str(d["value"])[:4000] for d in todos[0].get("descriptions") or [] if d.get("value")), None)
    cwes = [
        d["cweId"] for c in todos for p in c.get("problemTypes") or []
        for d in p.get("descriptions") or []
        if isinstance(d.get("cweId"), str) and _CWE.fullmatch(d["cweId"])
    ]
    # CVSS más nuevo que haya; el del fabricante antes que el de CISA.
    gravedad = next((
        float(n) for clave in ("cvssV4_0", "cvssV3_1", "cvssV3_0") for c in todos
        for m in c.get("metrics") or []
        if isinstance(n := (m.get(clave) or {}).get("baseScore"), (int, float)) and 0 <= n <= 10
    ), None)
    return {
        "cve": meta["cveId"], "descripcion": descripcion, "cwes": list(dict.fromkeys(cwes))[:20],
        "gravedad": gravedad,
        "publicada": (_texto(meta.get("datePublished"), 40) or "")[:10] or None,
    }


def cwes_validos(valores) -> list[str]:
    return [v for v in valores or [] if isinstance(v, str) and _CWE.fullmatch(v)][:20]


# ---------- NVD (respaldo) ----------

_CPE = {
    ("7-zip", "7-zip"): "7zip",
    ("google", "chrome"): "chrome",
    ("adobe", "acrobat_reader"): "reader",
    ("adobe", "acrobat_reader_dc"): "reader",
}


def leer_nvd(respuesta: dict) -> list[Regla]:
    reglas: list[Regla] = []
    for item in respuesta.get("vulnerabilities") or []:
        cve = item.get("cve") or {}
        if not es_cve(cve.get("id")) or cve.get("vulnStatus") == "Rejected":
            continue
        publicada = (_texto(cve.get("published"), 40) or "")[:10] or None
        for configuracion in cve.get("configurations") or []:
            for nodo in configuracion.get("nodes") or []:
                for match in nodo.get("cpeMatch") or []:
                    partes = str(match.get("criteria", "")).split(":")
                    if len(partes) != 13 or not match.get("vulnerable"):
                        continue
                    producto = _CPE.get((partes[3], partes[4]))
                    if producto is None:
                        continue
                    rama = partes[9] if partes[9] in ("classic", "continuous") else None
                    comun = dict(producto=producto, paquete=rama, publicada=publicada)
                    desde = _version(match.get("versionStartIncluding")
                                     or match.get("versionStartExcluding"))
                    menor = _version(match.get("versionEndExcluding"))
                    hasta = _version(match.get("versionEndIncluding"))
                    if desde or menor or hasta:
                        reglas.append(Regla(cve["id"], "nvd", "rango", desde=desde,
                                            hasta=menor or hasta,
                                            hasta_incluye=bool(hasta and not menor), **comun))
                    elif exacta := _version(partes[5]):
                        reglas.append(Regla(cve["id"], "nvd", "exacta", desde=exacta, **comun))
                    else:
                        reglas.append(Regla(cve["id"], "nvd", "rango", **comun))
    return list(dict.fromkeys(reglas))


# ---------- MSRC (Edge) ----------

_TABLA_EDGE = re.compile(
    r"Microsoft Edge (?:Channel\s*\|?\s*)?Version.{0,600}?</thead>.{0,300}?(\d{2,3}\.0\.\d{3,4}\.\d{1,4})", re.S)


def leer_msrc(documento: dict) -> list[Regla]:
    edge = {
        p.get("ProductID")
        for p in (documento.get("ProductTree") or {}).get("FullProductName") or []
        if str(p.get("Value", "")).startswith("Microsoft Edge (Chromium-based)")
        and "Android" not in str(p.get("Value")) and "iOS" not in str(p.get("Value"))
    }
    reglas: list[Regla] = []
    for falla in documento.get("Vulnerability") or []:
        cve = falla.get("CVE")
        estados = falla.get("ProductStatuses") or []
        if not es_cve(cve) or not any(edge & set(e.get("ProductID") or []) for e in estados):
            continue
        historia = falla.get("RevisionHistory") or [{}]
        publicada = (_texto(historia[0].get("Date"), 40) or "")[:10] or None
        construcciones = [
            v for r in falla.get("Remediations") or []
            if edge & set(r.get("ProductID") or []) and (v := _version(r.get("FixedBuild")))
        ]
        notas = " ".join(str(n.get("Value", "")) for n in falla.get("Notes") or [])
        fijas = {v for v in construcciones if re.fullmatch(r"\d+(\.\d+){3}", v)}
        # A veces la versión está solo en la tabla de las preguntas frecuentes.
        if not fijas and (m := _TABLA_EDGE.search(notas)):
            fijas = {m[1]}
        # O está mal escrita ("96.0 1954.29"): solo es seguro a partir de la versión mayor siguiente.
        if not fijas:
            fijas = {f"{int(m[1]) + 1}.0.0.0"
                     for v in construcciones if (m := re.match(r"(\d{2,3})\.0\b", v))}

        def regla(tipo, **campos):
            return Regla(cve, "msrc", tipo, "edge", publicada=publicada, **campos)

        if fijas:
            reglas += [regla("corregida", hasta=v) for v in sorted(fijas)]
        elif "already been fully mitigated" in notas:
            reglas.append(regla("no_afecta"))
        else:
            reglas.append(regla("sin_dato"))
    return reglas


# ---------- Mozilla ----------

_FIREFOX = re.compile(r"Firefox( ESR)? (\d+(?:\.\d+)*)")


def leer_mozilla(aviso: dict) -> list[Regla]:
    """Un archivo mfsaAAAA-NN.yml ya interpretado."""
    try:
        fecha = datetime.strptime(str(aviso.get("announced")), "%B %d, %Y").date().isoformat()
    except ValueError:
        fecha = None
    corregidas = [
        ("esr" if m[1] else "release", m[2])
        for texto in aviso.get("fixed_in") or []
        if (m := _FIREFOX.fullmatch(str(texto).strip()))
    ]
    cves = [c for c in (aviso.get("advisories") or {}) if es_cve(c)]
    return [
        Regla(cve, "mozilla", "corregida", "firefox", paquete=rama, hasta=version, publicada=fecha)
        for cve in cves for rama, version in corregidas
    ]


# ---------- Distribuciones ----------

# paquete fuente -> producto
PAQUETES_UBUNTU = {"7zip": "7zip", "p7zip": "7zip", "firefox": "firefox"}
PAQUETES_DEBIAN = {"7zip": "7zip", "p7zip": "7zip", "firefox-esr": "firefox"}
SUITES_DEBIAN = {"bullseye": "11", "bookworm": "12", "trixie": "13"}
_UBUNTU = re.compile(r"Ubuntu(?::Pro)?:(\d\d\.04):LTS")


def leer_ubuntu(registro: dict) -> list[Regla]:
    """Un archivo UBUNTU-CVE-*.json (formato OSV)."""
    cves = [c for c in registro.get("upstream") or [] if es_cve(c)]
    if not cves or registro.get("withdrawn"):
        return []
    publicada = (_texto(registro.get("published"), 40) or "")[:10] or None
    reglas: list[Regla] = []
    for afectado in registro.get("affected") or []:
        paquete = afectado.get("package") or {}
        nombre = paquete.get("name")
        sistema = _UBUNTU.fullmatch(str(paquete.get("ecosystem")))
        if nombre not in PAQUETES_UBUNTU or not sistema:
            continue
        corregida = next(
            (e["fixed"] for r in afectado.get("ranges") or [] for e in r.get("events") or []
             if "fixed" in e),
            None,
        )
        reglas.append(Regla(
            cves[0], "ubuntu", "corregida" if corregida else "sin_corregir",
            PAQUETES_UBUNTU[nombre], paquete=nombre, ecosistema=f"ubuntu:{sistema[1]}",
            hasta=_texto(corregida), publicada=publicada,
        ))
    return reglas


def leer_debian(seguimiento: dict) -> list[Regla]:
    """El JSON completo del Debian Security Tracker."""
    reglas: list[Regla] = []
    for paquete, producto in PAQUETES_DEBIAN.items():
        for cve, datos in (seguimiento.get(paquete) or {}).items():
            if not es_cve(cve):
                continue
            for suite, version in SUITES_DEBIAN.items():
                estado = (datos.get("releases") or {}).get(suite)
                if not estado:
                    continue
                corregida = _texto(estado.get("fixed_version"))
                if estado.get("status") == "resolved" and corregida:
                    # "0" es la forma de Debian de decir que esa versión nunca estuvo afectada.
                    tipo = "no_afecta" if corregida == "0" else "corregida"
                elif estado.get("status") == "open":
                    # "unimportant": Debian dice que en su paquete no es un problema.
                    tipo = "no_afecta" if estado.get("urgency") == "unimportant" else "sin_corregir"
                    corregida = None
                else:
                    tipo, corregida = "sin_dato", None
                reglas.append(Regla(
                    cve, "debian", tipo, producto, paquete=paquete,
                    ecosistema=f"debian:{version}", hasta=corregida,
                ))
    return reglas
