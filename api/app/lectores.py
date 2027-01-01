"""Convierte lo que publica cada fuente en reglas. No toca la red ni la base."""
import html
import re
from dataclasses import replace
from datetime import date, datetime

from app import versiones
from app.evaluacion import CON_SISTEMA, Regla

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
    if vendor in ("n/a", "postgresql", "the postgresql global development group") \
            and product == "postgresql":
        return "postgresql"
    if vendor == "apache software foundation" and product == "apache http server":
        return "apache"
    if vendor in ("f5", "nginx") and product in ("nginx open source", "nginx"):
        return "nginx"
    if vendor in ("rarlab", "win.rar gmbh") and product == "winrar":
        return "winrar"
    if vendor == "notepad-plus-plus" and product in ("notepad-plus-plus", "notepad++"):
        return "notepad"
    if vendor == "adobe" and (product.startswith("acrobat reader")
                              or product.startswith("acrobat and reader")):
        return "reader"
    if vendor.startswith("zoom ") or (vendor == "n/a" and product.startswith("zoom ")):
        # Rooms, VDI, los SDK y los servidores son otros programas.
        if re.match(r"zoom (workplace|clients?|desktop client|for windows client|apps)\b", product) \
                and not re.search(r"\bvdi\b|plugin|\bfor (android|ios|macos)$", product.split(",")[0]):
            return "zoom"
        return None
    if vendor == "teamviewer" and re.match(
            r"(remote )?(full client|host)\b|remote( client| \((full client|host)\))?$|teamviewer$", product):
        return "teamviewer"
    if vendor == "anydesk" and product == "anydesk":
        return "anydesk"
    if vendor == "the document foundation" and product == "libreoffice":
        return "libreoffice"
    if vendor == "videolan" and product in ("vlc", "vlc media player"):
        return "vlc"
    if vendor == "microsoft" and re.match(r"\.net (core )?\d", product):
        return "dotnet"
    if vendor == "oracle corporation" and "java se" in product:
        return "java"
    return None


def _sistemas(*textos) -> list[str | None]:
    """Para qué sistema es la regla: [None] si no lo dice, [] si es solo de otros."""
    junto = " ".join(str(t) for t in textos).lower()
    propios = [s for s in ("windows", "linux") if s in junto]
    if propios:
        return [None] if len(propios) == 2 else propios
    return [] if re.search(r"mac ?os|\bios\b|ipados|android", junto) else [None]


def _reglas_java(v: dict, regla) -> list[Regla]:
    """Oracle nombra la última versión afectada de cada rama; las anteriores también lo están."""
    texto = _texto(v.get("version")) or ""
    if ":" in texto:
        de, texto = texto.split(":", 1)
        if "java se" not in de.lower():
            return []           # GraalVM
    if texto.endswith("-perf"):
        return []               # paquete pago aparte, con su propia numeración
    tope = versiones.java(texto)
    if tope is None:
        return [regla("sin_dato")]
    return [regla("rango", desde=tope.split(".")[0], hasta=tope, hasta_incluye=True)]


def _reglas_dotnet(v: dict, product: str, regla) -> list[Regla]:
    rama = re.search(r"\d+\.\d+", product)[0]
    menor, hasta = _version(v.get("lessThan")), _version(v.get("lessThanOrEqual"))
    # "11.0.0-rc.2" o "11.0 RC1": se corrigió antes de la versión final.
    if menor and re.match(re.escape(rama) + r"(\.\d+)?(-| RC)", menor):
        menor = rama + ".0"
    tope = menor or hasta
    # "9.0.319" es numeración del SDK: no dice cuál runtime lo corrige.
    if not tope or not re.fullmatch(r"\d+\.\d+\.\d{1,2}", tope):
        if not tope or not re.fullmatch(re.escape(rama) + r"\.0", tope):
            return [regla("sin_dato", desde=rama)]
    return [regla("rango", desde=rama, hasta=tope, hasta_incluye=menor is None)]


def _reglas_con_sistema(v: dict, producto: str, product: str, plataformas, regla) -> list[Regla]:
    crudo = f"{v.get('version')} {v.get('lessThan')} {v.get('lessThanOrEqual')}"
    # Lo más específico manda: lo que dice la versión, el nombre del producto, la lista.
    for textos in ((crudo,), (product,), tuple(plataformas or [])):
        sistemas = _sistemas(*textos)
        if sistemas != [None]:
            break
    if not sistemas:
        return []
    if producto == "java":
        nuevas = _reglas_java(v, regla)
    elif producto == "dotnet":
        nuevas = _reglas_dotnet(v, product, regla)
    else:
        if producto == "libreoffice":      # escribieron "7-1" por "7.1"
            v = v | {"version": re.sub(r"^(\d+)-(\d+)$", r"\1.\2", str(v.get("version")))}
        nuevas = [_una_regla(v, regla)]
        if producto == "libreoffice":
            nuevas = [_sin_prueba(r) for r in nuevas]
    return [replace(r, paquete=s) for r in nuevas for s in sistemas]


def _sin_prueba(r: Regla) -> Regla:
    """LibreOffice 7.6.7.1 y 7.6.7.2 son pruebas de la 7.6.7: se compara con tres números."""
    def corto(t):
        return ".".join(t.split(".")[:3]) if t else t
    return replace(r, desde=corto(r.desde), hasta=corto(r.hasta))


def _por_cambios(version: str | None, cambios, regla) -> list[Regla]:
    """"Afectada desde X; corregida en 1.26.3 y en 1.27.4": un tramo por rama corregida."""
    fijas = sorted(
        {c for x in cambios or [] if x.get("status") == "unaffected"
         and (c := _version(x.get("at"))) and re.fullmatch(r"\d+(\.\d+)+", c)},
        key=lambda t: [int(p) for p in t.split(".")])
    if not fijas or not version or not re.fullmatch(r"\d+(\.\d+)*", version):
        return []
    # El primer tramo arranca en la versión afectada; los demás, al empezar su rama.
    desde = [version] + [f.rsplit(".", 1)[0] + ".0" for f in fijas[1:]]
    return [regla("rango", desde=d, hasta=h) for d, h in zip(desde, fijas)]


def _reglas_de_version(v: dict, cve: str, producto: str, publicada) -> list[Regla]:
    def regla(tipo, **campos):
        return Regla(cve, "cvelist", tipo, producto, publicada=publicada, **campos)

    if v.get("lessThan") == "*" and (tramos := _por_cambios(
            _version(v.get("version")), v.get("changes"), regla)):
        return tramos
    return [_una_regla(v, regla)]


def _una_regla(v: dict, regla) -> Regla:

    version = _version(v.get("version"))
    menor, hasta = _version(v.get("lessThan")), _version(v.get("lessThanOrEqual"))
    if menor:
        menor = re.sub(r"^<\s*", "", menor)     # LibreOffice: lessThan "< 26.2.7"
    if menor or hasta:
        tope = menor or hasta
        # Zoom: lessThan "see references".
        if not re.search(r"\d", tope):
            return regla("sin_dato")
        # Chrome publica version == lessThan: es "todo lo anterior".
        desde = version if version != tope else None
        if desde and not re.fullmatch(r"[\d.]+", desde):
            desde = None
        return regla("rango", desde=desde, hasta=tope, hasta_incluye=menor is None)
    if version:
        if m := re.fullmatch(r"(?:prior to|before|<)\s*(?:version\s*)?([\d.]+)", version, re.I):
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
            if producto in CON_SISTEMA:
                def regla(tipo, **campos):
                    return Regla(cve, "cvelist", tipo, producto, publicada=publicada, **campos)

                versiones_afectadas = [v for v in afectado.get("versions") or []
                                       if v.get("status") == "affected"]
                for v in versiones_afectadas or [{}]:
                    reglas += _reglas_con_sistema(
                        v, producto, str(afectado.get("product", "")).lower().strip(),
                        afectado.get("platforms"), regla)
                continue
            nuevas = [
                r for v in afectado.get("versions") or [] if v.get("status") == "affected"
                for r in _reglas_de_version(v, cve, producto, publicada)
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
    ("rarlab", "winrar"): "winrar",
    ("zoom", "zoom"): "zoom",
    ("zoom", "meetings"): "zoom",
    ("zoom", "workplace"): "zoom",
    ("zoom", "workplace_desktop"): "zoom",
    ("teamviewer", "teamviewer"): "teamviewer",
    ("teamviewer", "remote"): "teamviewer",
    ("teamviewer", "full_client"): "teamviewer",
    ("teamviewer", "host"): "teamviewer",
    ("anydesk", "anydesk"): "anydesk",
    ("libreoffice", "libreoffice"): "libreoffice",
    ("videolan", "vlc_media_player"): "vlc",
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
                    if producto in CON_SISTEMA:
                        if partes[10] not in ("*", "-", "windows", "linux", "linux_kernel"):
                            continue        # macos, iphone_os, android
                        rama = partes[10].removesuffix("_kernel") if partes[10] not in "*-" else None
                    comun = dict(producto=producto, paquete=rama, publicada=publicada)
                    if producto in CON_SISTEMA and partes[5] == "-":
                        # "-" es "no se sabe cuál", no "todas".
                        reglas.append(Regla(cve["id"], "nvd", "sin_dato", **comun))
                        continue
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
    return list(dict.fromkeys(_sin_prueba(r) if r.producto == "libreoffice" else r for r in reglas))


# ---------- Microsoft 365 y Office ----------

_MES = {m: i for i, m in enumerate(
    "January February March April May June July August September October November December".split(), 1)}
_SECCION_OFFICE = re.compile(
    r"<h2[^>]*>\s*(" + "|".join(_MES) + r")\s+(\d{1,2}),\s+(20\d\d)\s*</h2>")
_COMPILACION_OFFICE = re.compile(
    r"(Volume Licensed)?:\s+Version\s+(\d{4})\s+\(Build\s+(\d{5}\.\d{4,5})\)")


def leer_office(pagina: str) -> list[Regla]:
    """Notas de seguridad de Office: por fecha, la compilación corregida de cada canal y sus CVE.

    `paquete` es la línea: "2611", o "2108 volumen" para la edición por volumen, que puede
    cambiar de número de compilación (14332 -> 14334) sin cambiar de versión.
    """
    trozos = _SECCION_OFFICE.split(pagina)
    secciones = sorted(
        (date(int(anio), _MES[mes], int(dia)).isoformat(), cuerpo)
        for mes, dia, anio, cuerpo in zip(*[iter(trozos[1:])] * 4))
    por_cve: dict[str, tuple[str, dict[str, set[str]]]] = {}
    for fecha, cuerpo in secciones:
        fijas: dict[str, set[str]] = {}
        for volumen, version, compilacion in _COMPILACION_OFFICE.findall(cuerpo):
            fijas.setdefault(version + (" volumen" if volumen else ""), set()).add(compilacion)
        for cve in set(_CVE.findall(cuerpo)):
            # Si se corrigió dos veces, en cada línea vale la última corrección.
            por_cve.setdefault(cve, (fecha, {}))[1].update(fijas)
    reglas = []
    for cve, (fecha, lineas) in sorted(por_cve.items()):
        reglas += [Regla(cve, "office", "corregida", "office", paquete=linea, hasta=f"16.0.{f}",
                         publicada=fecha) for linea, fijas in lineas.items() for f in sorted(fijas)] \
            or [Regla(cve, "office", "sin_dato", "office", publicada=fecha)]
    return reglas


# ---------- .NET: qué versión publicada corrige cada CVE ----------

def leer_dotnet(rama: dict) -> list[Regla]:
    """El releases.json de una rama. Resuelve los avisos que solo dan la versión del SDK."""
    ultimas: dict[str, Regla] = {}
    for p in sorted(rama.get("releases") or [], key=lambda p: str(p.get("release-date"))):
        version = str((p.get("runtime") or {}).get("version") or "").split("-")[0]
        fecha = (_texto(p.get("release-date"), 40) or "")[:10] or None
        if not re.fullmatch(r"\d+\.\d+\.\d{1,2}", version):
            continue
        for c in p.get("cve-list") or []:
            if es_cve(c.get("cve-id")):
                ultimas[c["cve-id"]] = Regla(
                    c["cve-id"], "dotnet", "corregida", "dotnet",
                    desde=version.rsplit(".", 1)[0], hasta=version, publicada=fecha)
    return list(ultimas.values())


# ---------- Boletines de Zoom ----------

_ZOOM_NUESTRO = re.compile(
    r"Zoom (Workplace|Desktop Client|Client for Meetings|Clients?)( Desktop App| Apps?)?"
    r"( for [A-Za-z]+| all supported platforms)?\b(?! (VDI|SDK|Rooms))", re.I)


def boletines_zoom(pagina: str) -> list[str]:
    return sorted(set(re.findall(r"ZSB-\d{5}", pagina)))


def leer_zoom(pagina: str) -> list[Regla]:
    """Un boletín. Lo que no está en "Affected Products" no está afectado."""
    texto = re.sub(r"<(script|style)\b.*?</\1>", "", pagina, flags=re.S)
    texto = html.unescape(re.sub(r"<[^>]+>", "\n", texto)).replace("\xa0", " ")
    cve = _CVE.search(texto)
    zona = re.search(r"Affected Products:?(.*?)\n\s*(?:Source|Revision)\b", texto, re.S)
    fecha = re.findall(r"\b(\d\d)/(\d\d)/(20\d\d)\b", texto[zona.end():] if zona else "")
    if not cve or not zona or not fecha:
        raise ValueError("No se pudo leer un boletín de Zoom")
    publicada = min(f"{a}-{m}-{d}" for m, d, a in fecha)
    reglas: dict[str, list[Regla]] = {"windows": [], "linux": []}

    def regla(tipo, sistema, **campos):
        return Regla(cve[0], "zoom", tipo, "zoom", paquete=sistema, publicada=publicada, **campos)

    for linea in (" ".join(x.split()) for x in zona[1].split("\n")):
        m = _ZOOM_NUESTRO.match(linea)
        if not m or re.search(r"\b(VDI|SDK|Rooms?|Plugin|Controller)\b", linea, re.I):
            continue
        sistemas = _sistemas(m[0])
        resto = linea[m.end():]
        inicio = re.search(r"starting (?:on|from|with) version (\d+(?:\.\d+)+)", resto)
        antes = re.search(r"\bbefore (?:versions? )?(.*)", resto)
        numeros = re.findall(r"\d+(?:\.\d+)+", antes[1] if antes else resto)
        numeros.sort(key=lambda t: [int(p) for p in t.split(".")])
        for s in ("windows", "linux") if sistemas == [None] else sistemas:
            if not numeros:
                reglas[s].append(regla("sin_dato", s))
            elif antes and "except" not in resto:
                # "7.2.0 and 7.1.9 in their respective branches": un tramo por rama.
                desde = [inicio[1] if inicio else None] + [n.rsplit(".", 1)[0] + ".0" for n in numeros[1:]]
                reglas[s] += [regla("rango", s, desde=d, hasta=h) for d, h in zip(desde, numeros)]
            elif antes:
                reglas[s].append(regla("sin_dato", s))
            else:
                reglas[s] += [regla("rango", s, desde=n, hasta=n, hasta_incluye=True) for n in numeros]
    return [r for s, lista in reglas.items() for r in lista or [regla("no_afecta", s)]]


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
_THUNDERBIRD = re.compile(r"Thunderbird(?: ESR)? (\d+(?:\.\d+)*)")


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
    # Thunderbird: cada versión mayor es su rama, como en las reglas "corregida" de Chrome.
    correo = [
        m[1] for texto in aviso.get("fixed_in") or []
        if (m := _THUNDERBIRD.fullmatch(str(texto).strip()))
    ]
    return [
        Regla(cve, "mozilla", "corregida", "thunderbird", hasta=version, publicada=fecha)
        for cve in cves for version in correo
    ] + [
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


# ---------- Paquetes de las distribuciones (parches del sistema) ----------
# Cada aviso: (ecosistema, paquete, cve) -> (versión que corrige o None, publicada).
# Corregida "0" quiere decir "no afecta".

_PAQUETE_VALIDO = re.compile(r"[A-Za-z0-9][A-Za-z0-9+._-]{0,199}")


def sumar_avisos_ubuntu(registro: dict, avisos: dict) -> None:
    cves = [c for c in registro.get("upstream") or [] if es_cve(c)]
    if not cves or registro.get("withdrawn"):
        return
    publicada = (_texto(registro.get("published"), 40) or "")[:10] or None
    for afectado in registro.get("affected") or []:
        paquete = afectado.get("package") or {}
        nombre = str(paquete.get("name"))
        sistema = _UBUNTU.fullmatch(str(paquete.get("ecosystem")))
        if not sistema or sistema[1] < "22.04" or not _PAQUETE_VALIDO.fullmatch(nombre):
            continue
        corregida = _texto(next(
            (e["fixed"] for r in afectado.get("ranges") or [] for e in r.get("events") or []
             if "fixed" in e), None))
        clave = (f"ubuntu:{sistema[1]}", nombre, cves[0])
        anterior = avisos.get(clave)
        pro = str(paquete.get("ecosystem")).startswith("Ubuntu:Pro")
        # La corrección del soporte estándar manda sobre la de Pro.
        if anterior is None or (corregida and (anterior[0] is None or not pro)):
            avisos[clave] = (corregida, publicada)


def leer_avisos_debian(seguimiento: dict, desde_anio: str) -> list[tuple]:
    avisos = []
    for paquete, cves in seguimiento.items():
        if not _PAQUETE_VALIDO.fullmatch(str(paquete)):
            continue
        for cve, datos in cves.items():
            if not es_cve(cve) or cve[4:8] < desde_anio:
                continue
            for suite, version in SUITES_DEBIAN.items():
                estado = (datos.get("releases") or {}).get(suite)
                if not estado:
                    continue
                corregida = _texto(estado.get("fixed_version"))
                if estado.get("status") == "resolved" and corregida:
                    pass
                elif estado.get("status") == "open":
                    corregida = "0" if estado.get("urgency") == "unimportant" else None
                else:
                    continue
                avisos.append((f"debian:{version}", paquete, cve, corregida, None))
    return avisos


_RHEL = re.compile(r"Red Hat:enterprise_linux:(8|9|10(?:\.\d)?)(?:::.*)?")


def sumar_avisos_redhat(registro: dict, avisos: dict, desde: str) -> None:
    publicada = (_texto(registro.get("published"), 40) or "")[:10]
    if publicada < desde or registro.get("withdrawn"):
        return
    cves = [c for c in registro.get("upstream") or registro.get("related") or [] if es_cve(c)]
    for afectado in registro.get("affected") or []:
        paquete = afectado.get("package") or {}
        nombre = str(paquete.get("name"))
        sistema = _RHEL.fullmatch(str(paquete.get("ecosystem")))
        if not sistema or not _PAQUETE_VALIDO.fullmatch(nombre):
            continue
        corregida = _texto(next(
            (e["fixed"] for r in afectado.get("ranges") or [] for e in r.get("events") or []
             if "fixed" in e), None))
        if not corregida:
            continue
        for cve in cves:
            clave = (f"rhel:{sistema[1]}", nombre, cve)
            # Si hay varios avisos para lo mismo, la primera corrección.
            if clave not in avisos or publicada < avisos[clave][1]:
                avisos[clave] = (corregida, publicada)


# ---------- Parches de Windows (MSRC) ----------

_WINDOWS = re.compile(r"(Windows (?:10|11)|Windows Server)\b")
_REVISION = re.compile(r"10\.0\.(\d{5})\.(\d{1,6})")


def leer_msrc_windows(documento: dict) -> list[dict]:
    """Por CVE, sistema y compilación: la revisión que lo corrige (la más alta publicada)."""
    productos = {}
    for p in (documento.get("ProductTree") or {}).get("FullProductName") or []:
        if m := _WINDOWS.match(str(p.get("Value", ""))):
            productos[p.get("ProductID")] = "windows server" if m[1] == "Windows Server" else "windows"
    parches: dict = {}
    for falla in documento.get("Vulnerability") or []:
        cve = falla.get("CVE")
        if not es_cve(cve):
            continue
        historia = falla.get("RevisionHistory") or [{}]
        publicada = (_texto(historia[0].get("Date"), 40) or "")[:10] or None
        for remedio in falla.get("Remediations") or []:
            m = _REVISION.fullmatch(str(remedio.get("FixedBuild", "")).strip())
            if not m:
                continue
            for producto in {productos[i] for i in remedio.get("ProductID") or [] if i in productos}:
                clave = (cve, producto, int(m[1]))
                if clave not in parches or int(m[2]) > parches[clave]["revision"]:
                    parches[clave] = {"cve": cve, "producto": producto, "compilacion": int(m[1]),
                                      "revision": int(m[2]), "publicada": publicada}
    return list(parches.values())
