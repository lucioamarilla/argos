"""Sincronización: lo único que escribe argos_vulnerabilidades.

    python -m app.sync              queda corriendo: cola cada 5 s, fuentes cada 12 h
    python -m app.sync --una-vez    actualiza las fuentes vencidas y sale

Si una fuente falla, sus datos anteriores quedan como estaban y no se actualiza
ultimo_exito: el motor la va a ver vieja y va a responder "no lo sé".
"""
import csv
import json
import logging
import os
import re
import sys
import tarfile
import threading
import time
import urllib.error
import zipfile
from dataclasses import asdict
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import yaml
from sqlalchemy import bindparam, text

from app import lectores
from app.db import CENTRAL, USUARIOS, motor
from app.descargas import MB, bajar, bajar_a_archivo, bajar_json

log = logging.getLogger("argos.sync")

DATOS = os.environ.get("ARGOS_DATOS", "/datos")
CADA = timedelta(hours=12)
REINTENTO = timedelta(minutes=30)
DESDE = "2021-01-01"   # cobertura: fallas publicadas desde esta fecha

# Sin la API de GitHub: sin clave permite 60 pedidos por hora.
CVELIST = "https://github.com/CVEProject/cvelistV5/releases"
CVELIST_DIA = CVELIST + "/download/cve_{0}_at_end_of_day/{0}_delta_CVEs_at_end_of_day.zip"
CVE_API = "https://cveawg.mitre.org/api/cve/"
NVD = "https://services.nvd.nist.gov/rest/json/cves/2.0"
REDHAT = "https://osv-vulnerabilities.storage.googleapis.com/Red%20Hat/all.zip"
NVD_CPE = ["cpe:2.3:a:7-zip:7-zip", "cpe:2.3:a:google:chrome", "cpe:2.3:a:rarlab:winrar",
           "cpe:2.3:a:adobe:acrobat_reader", "cpe:2.3:a:adobe:acrobat_reader_dc",
           "cpe:2.3:a:zoom:zoom", "cpe:2.3:a:zoom:meetings", "cpe:2.3:a:zoom:workplace",
           "cpe:2.3:a:zoom:workplace_desktop", "cpe:2.3:a:teamviewer:teamviewer",
           "cpe:2.3:a:teamviewer:remote", "cpe:2.3:a:teamviewer:full_client",
           "cpe:2.3:a:teamviewer:host", "cpe:2.3:a:anydesk:anydesk",
           "cpe:2.3:a:libreoffice:libreoffice", "cpe:2.3:a:videolan:vlc_media_player"]
# Subirlo al agregar programas: obliga a releer todo lo ya publicado, no solo lo nuevo.
CATALOGO = 2
OFFICE = ("https://learn.microsoft.com/en-us/officeupdates/"
          "microsoft365-apps-security-updates")
DOTNET = "https://builds.dotnet.microsoft.com/dotnet/release-metadata/"
ZOOM = "https://www.zoom.com/en/trust/security-bulletin/"
# La lista muestra los últimos veinte. De los anteriores, los que ni CVE List ni NVD explican.
ZOOM_ANTERIORES = ["ZSB-23025", "ZSB-24029", "ZSB-25024"]
COMPROBADOS = Path(__file__).with_name("comprobados.csv")
MSRC = "https://api.msrc.microsoft.com/cvrf/v3.0/updates"
MOZILLA = ("https://github.com/mozilla/foundation-security-advisories/"
           "archive/refs/heads/master.tar.gz")
UBUNTU = "https://security-metadata.canonical.com/osv/osv-all.tar.xz"
DEBIAN = "https://security-tracker.debian.org/tracker/data/json"
KEV = ("https://raw.githubusercontent.com/cisagov/kev-data/develop/"
       "known_exploited_vulnerabilities.json")
EPSS = "https://api.first.org/data/v1/epss"


# ---------- escritura ----------

def guardar(conexion, fuente: str, lote: str | None, reglas) -> None:
    """Reemplaza un lote, o toda la fuente si lote es None."""
    conexion.execute(
        text("DELETE FROM reglas WHERE fuente_id = :f"
             + (" AND lote = :l" if lote is not None else "")),
        {"f": fuente, "l": lote},
    )
    filas = []
    for r in reglas:
        fila = asdict(r)
        fila.update(fuente_id=r.fuente, cve_id=r.cve, lote=lote or "todo")
        filas.append(fila)
    if filas:
        conexion.execute(text(
            "INSERT INTO reglas (fuente_id, lote, cve_id, tipo, producto, paquete, ecosistema,"
            " desde, hasta, hasta_incluye, publicada) VALUES (:fuente_id, :lote, :cve_id, :tipo,"
            " :producto, :paquete, :ecosistema, :desde, :hasta, :hasta_incluye, :publicada)"
        ), filas)


def guardar_avisos(conexion, fuente: str, avisos) -> None:
    """Reemplaza los avisos de paquetes de una distribución. Son cientos de miles: van por COPY."""
    conexion.execute(text("DELETE FROM avisos_paquetes WHERE fuente_id = :f"), {"f": fuente})
    cursor = conexion.connection.cursor()
    with cursor.copy("COPY avisos_paquetes (fuente_id, ecosistema, paquete, cve_id, corregida,"
                     " publicada) FROM STDIN") as copia:
        for a in avisos:
            copia.write_row((fuente, *a))


def guardar_parches(conexion, lote: str, parches) -> None:
    conexion.execute(text("DELETE FROM parches_windows WHERE lote = :l"), {"l": lote})
    if parches:
        conexion.execute(text(
            "INSERT INTO parches_windows (lote, cve_id, producto, compilacion, revision, publicada)"
            " VALUES (:l, :cve, :producto, :compilacion, :revision, :publicada)"
        ), [p | {"l": lote} for p in parches])


def guardar_detalle(conexion, registro: dict) -> None:
    detalle = lectores.leer_detalle(registro)
    if detalle:
        conexion.execute(text(
            "INSERT INTO detalles (cve_id, descripcion, cwes, gravedad, publicada) "
            "VALUES (:cve, :descripcion, :cwes, :gravedad, :publicada) ON CONFLICT (cve_id) "
            "DO UPDATE SET descripcion = :descripcion, cwes = :cwes, gravedad = :gravedad,"
            " publicada = :publicada"
        ), detalle)


def _cves_de_interes(conexion) -> set[str]:
    """Los CVE que Argos puede llegar a mostrar: de ellos se guarda el detalle."""
    return set(conexion.execute(text(
        "SELECT cve_id FROM reglas UNION SELECT cve_id FROM kev "
        "UNION SELECT cve_id FROM avisos_paquetes UNION SELECT cve_id FROM parches_windows "
        "UNION SELECT cve_id FROM consultas_cve WHERE encontrada")).scalars())


def exigir(reglas: list, minimo: int, fuente: str) -> list:
    """Una respuesta vacía o casi vacía es un error, no "no hay fallas"."""
    if len(reglas) < minimo:
        raise ValueError(f"{fuente} devolvió {len(reglas)} reglas; se esperaban al menos {minimo}")
    return reglas


# ---------- fuentes ----------

def _registros_zip(ruta: str):
    with zipfile.ZipFile(ruta) as z:
        for info in z.infolist():
            nombre = info.filename.rsplit("/", 1)[-1]
            if nombre.startswith("CVE-") and nombre.endswith(".json") and info.file_size < 5 * MB:
                yield nombre[:-5], z.read(info)


def _nuestro(crudo: bytes) -> bool:
    bajo = crudo.lower()
    return any(p in bajo for p in (b"chrome", b"7-zip", b"7zip", b"acrobat", b"postgresql",
                                   b"apache http server", b"nginx", b"winrar", b"notepad",
                                   b"zoom", b"teamviewer", b"anydesk", b"libreoffice",
                                   b"videolan", b"java se", b'".net '))


def _ultima_publicacion() -> tuple[str, str]:
    """(día, hora) de la última publicación horaria, por ejemplo ('2026-12-31', '1100')."""
    atom = bajar(CVELIST + ".atom", 5 * MB).decode("utf-8", "replace")
    encontrada = re.search(r"tag/cve_(\d{4}-\d\d-\d\d)_(\d{4})Z", atom)
    if not encontrada:
        raise ValueError("No se encontró la última publicación de CVE List")
    return encontrada[1], encontrada[2]


def _cvelist_completo(conexion) -> str:
    """Baja el volcado oficial (cientos de MB) y se queda solo con estos productos."""
    dia, hora = _ultima_publicacion()
    url = f"{CVELIST}/download/cve_{dia}_{hora}Z/{dia}_all_CVEs_at_midnight.zip.zip"
    externo, interno = os.path.join(DATOS, "cvelist.zip.zip"), os.path.join(DATOS, "cves.zip")
    try:
        bajar_a_archivo(url, externo, 2000 * MB)
        with zipfile.ZipFile(externo) as z:
            miembro = z.getinfo("cves.zip")
            if miembro.file_size > 3000 * MB:
                raise ValueError("cves.zip es más grande de lo esperado")
            z.extract(miembro, DATOS)
        os.remove(externo)
        por_cve = {}
        interes = _cves_de_interes(conexion)
        for nombre, crudo in _registros_zip(interno):
            nuestro = _nuestro(crudo)
            if not (nuestro or nombre in interes):
                continue
            registro = json.loads(crudo)
            reglas = []
            if nuestro:
                cve, reglas = lectores.leer_cve(registro)
                reglas = [r for r in reglas if (r.publicada or "") >= DESDE]
                if reglas:
                    por_cve[cve] = reglas
            if reglas or nombre in interes:
                guardar_detalle(conexion, registro)
        exigir([r for lista in por_cve.values() for r in lista], 1000, "cvelist")
        conexion.execute(text("DELETE FROM reglas WHERE fuente_id = 'cvelist'"))
        for cve, reglas in por_cve.items():
            guardar(conexion, "cvelist", cve, reglas)
    finally:
        for ruta in (externo, interno):
            if os.path.exists(ruta):
                os.remove(ruta)
    return dia


def _cvelist_delta(conexion, url: str) -> None:
    ruta = os.path.join(DATOS, "delta.zip")
    bajar_a_archivo(url, ruta, 500 * MB)
    interes = _cves_de_interes(conexion)
    for nombre, crudo in _registros_zip(ruta):
        registro = json.loads(crudo)
        cve, reglas = lectores.leer_cve(registro)
        if cve:
            reglas = [r for r in reglas if (r.publicada or "") >= DESDE]
            guardar(conexion, "cvelist", cve, reglas)
            if reglas or nombre in interes:
                guardar_detalle(conexion, registro)
    os.remove(ruta)


def sincronizar_cvelist(conexion, marca: dict) -> dict:
    hoy = datetime.now(timezone.utc).date()
    dia = marca.get("dia")
    if not dia or marca.get("catalogo") != CATALOGO or hoy - date.fromisoformat(dia) > timedelta(days=20):
        dia = _cvelist_completo(conexion)
    d = date.fromisoformat(dia)
    while d < hoy:
        try:
            _cvelist_delta(conexion, CVELIST_DIA.format(d.isoformat()))
        except urllib.error.HTTPError as error:
            if error.code != 404:
                raise
            # Falta el delta de un día: se vuelve a bajar todo.
            d = date.fromisoformat(_cvelist_completo(conexion))
            break
        d += timedelta(days=1)
    dia, hora = _ultima_publicacion()
    if dia == hoy.isoformat():
        _cvelist_delta(
            conexion, f"{CVELIST}/download/cve_{dia}_{hora}Z/{dia}_delta_CVEs_at_{hora}Z.zip"
        )
    return {"dia": hoy.isoformat(), "catalogo": CATALOGO}


def sincronizar_nvd(conexion, marca: dict) -> dict:
    reglas = []
    for cpe in NVD_CPE:
        inicio, total = 0, 1
        while inicio < total:
            time.sleep(6.5)   # sin clave: 5 pedidos cada 30 segundos
            pagina = bajar_json(
                f"{NVD}?virtualMatchString={cpe}&resultsPerPage=2000&startIndex={inicio}",
                100 * MB,
            )
            total = pagina["totalResults"]
            inicio += 2000
            reglas += [r for r in lectores.leer_nvd(pagina) if (r.publicada or "") >= DESDE]
    guardar(conexion, "nvd", None, exigir(list(dict.fromkeys(reglas)), 1000, "nvd"))
    return {"catalogo": CATALOGO}


def sincronizar_msrc(conexion, marca: dict) -> dict:
    vistos = dict(marca.get("documentos", {}))
    for doc in bajar_json(MSRC, 5 * MB)["value"]:
        if doc["InitialReleaseDate"][:10] < DESDE or vistos.get(doc["ID"]) == doc["CurrentReleaseDate"]:
            continue
        if not doc["CvrfUrl"].startswith("https://api.msrc.microsoft.com/"):
            raise ValueError("MSRC apunta a otro servidor")
        documento = bajar_json(doc["CvrfUrl"], 100 * MB)
        guardar(conexion, "msrc", doc["ID"], lectores.leer_msrc(documento))
        guardar_parches(conexion, doc["ID"], lectores.leer_msrc_windows(documento))
        vistos[doc["ID"]] = doc["CurrentReleaseDate"]
    total = conexion.execute(text("SELECT count(*) FROM reglas WHERE fuente_id = 'msrc'")).scalar_one()
    if total < 100:
        raise ValueError(f"msrc quedó con {total} reglas")
    parches = conexion.execute(text("SELECT count(*) FROM parches_windows")).scalar_one()
    if parches < 1000:
        raise ValueError(f"msrc quedó con {parches} parches de Windows")
    return {"documentos": vistos}


def sincronizar_office(conexion, marca: dict) -> dict:
    """Notas de versión de Microsoft: la única fuente que dice la compilación de cada canal."""
    reglas = [r for r in lectores.leer_office(bajar(OFFICE, 20 * MB).decode("utf-8", "replace"))
              if r.publicada >= DESDE]
    exigir(reglas, 2000, "office")
    ultima = max(r.publicada for r in reglas)
    # Sale todos los meses: si la última es vieja, cambió la página y no se está leyendo bien.
    if date.today() - date.fromisoformat(ultima) > timedelta(days=75):
        raise ValueError(f"office: el último aviso leído es del {ultima}")
    guardar(conexion, "office", None, reglas)
    return {}


def sincronizar_dotnet(conexion, marca: dict) -> dict:
    reglas = []
    for rama in bajar_json(DOTNET + "releases-index.json", MB)["releases-index"]:
        canal = str(rama.get("channel-version"))
        if re.fullmatch(r"\d{1,2}\.\d", canal) and float(canal) >= 5:
            reglas += lectores.leer_dotnet(bajar_json(f"{DOTNET}{canal}/releases.json", 20 * MB))
    guardar(conexion, "dotnet", None, exigir([r for r in reglas if (r.publicada or "") >= DESDE],
                                             100, "dotnet"))
    return {}


def sincronizar_zoom(conexion, marca: dict) -> dict:
    lista = lectores.boletines_zoom(bajar(ZOOM, 5 * MB).decode("utf-8", "replace"))
    exigir(lista, 10, "zoom")
    # Los de la lista se releen siempre: Zoom los corrige después de publicarlos.
    for boletin in lista + [b for b in ZOOM_ANTERIORES if b not in marca.get("anteriores", [])]:
        pagina = bajar(f"{ZOOM}{boletin.lower()}/", 5 * MB).decode("utf-8", "replace")
        guardar(conexion, "zoom", boletin, lectores.leer_zoom(pagina))
    return {"anteriores": ZOOM_ANTERIORES}


def sincronizar_comprobados(conexion, marca: dict) -> dict:
    """Correcciones que el fabricante dice, pero que no están en CVE List ni en NVD."""
    with COMPROBADOS.open(encoding="utf-8", newline="") as archivo:
        reglas = [lectores.Regla(f["cve"], "comprobados", "rango", f["producto"],
                                 paquete=f["sistema"] or None,
                                 desde=f["desde"] or None, hasta=f["corregida"],
                                 publicada=f["publicada"]) for f in csv.DictReader(archivo, delimiter=";")]
    guardar(conexion, "comprobados", None, exigir(reglas, 1, "comprobados"))
    return {}


def sincronizar_mozilla(conexion, marca: dict) -> dict:
    ruta = os.path.join(DATOS, "mozilla.tar.gz")
    bajar_a_archivo(MOZILLA, ruta, 100 * MB)
    reglas = []
    with tarfile.open(ruta) as tar:
        for m in tar:
            nombre = m.name.rsplit("/", 1)[-1]
            if m.isfile() and "/announce/" in m.name and nombre.endswith(".yml") and m.size < MB:
                aviso = yaml.safe_load(tar.extractfile(m).read())
                reglas += [r for r in lectores.leer_mozilla(aviso)
                           if (r.publicada or DESDE) >= DESDE]
    os.remove(ruta)
    guardar(conexion, "mozilla", None, exigir(list(dict.fromkeys(reglas)), 500, "mozilla"))
    return {}


def sincronizar_ubuntu(conexion, marca: dict) -> dict:
    ruta = os.path.join(DATOS, "ubuntu.tar.xz")
    bajar_a_archivo(UBUNTU, ruta, 1000 * MB)
    reglas, avisos = [], {}
    with tarfile.open(ruta) as tar:
        for m in tar:
            nombre = m.name.rsplit("/", 1)[-1]
            if not (m.isfile() and nombre.startswith("UBUNTU-CVE-") and m.size < 20 * MB):
                continue
            crudo = tar.extractfile(m).read()
            programa = b"7zip" in crudo or b"firefox" in crudo
            reciente = nombre[11:15] >= DESDE[:4]
            if not (programa or reciente):
                continue
            registro = json.loads(crudo)
            if programa:
                reglas += lectores.leer_ubuntu(registro)
            if reciente:
                lectores.sumar_avisos_ubuntu(registro, avisos)
    os.remove(ruta)
    guardar(conexion, "ubuntu", None, exigir(list(dict.fromkeys(reglas)), 50, "ubuntu"))
    filas = [(*clave, *valor) for clave, valor in avisos.items()]
    guardar_avisos(conexion, "ubuntu", exigir(filas, 10_000, "ubuntu (paquetes)"))
    return {}


def sincronizar_debian(conexion, marca: dict) -> dict:
    seguimiento = bajar_json(DEBIAN, 500 * MB)
    reglas = lectores.leer_debian(seguimiento)
    guardar(conexion, "debian", None, exigir(reglas, 500, "debian"))
    avisos = lectores.leer_avisos_debian(seguimiento, DESDE[:4])
    guardar_avisos(conexion, "debian", exigir(avisos, 10_000, "debian (paquetes)"))
    return {}


def sincronizar_redhat(conexion, marca: dict) -> dict:
    """Red Hat publica acá solo lo que ya corrigió (RHSA)."""
    ruta = os.path.join(DATOS, "redhat.zip")
    bajar_a_archivo(REDHAT, ruta, 500 * MB)
    avisos = {}
    with zipfile.ZipFile(ruta) as z:
        for info in z.infolist():
            if info.filename.startswith("RHSA-") and info.file_size < 20 * MB:
                lectores.sumar_avisos_redhat(json.loads(z.read(info)), avisos, DESDE)
    os.remove(ruta)
    filas = [(*clave, *valor) for clave, valor in avisos.items()]
    guardar_avisos(conexion, "redhat", exigir(filas, 5_000, "redhat"))
    return {}


def sincronizar_kev(conexion, marca: dict) -> dict:
    filas = [
        {"c": v["cveID"], "f": v.get("dateAdded"),
         "r": v.get("knownRansomwareCampaignUse") == "Known",
         "w": lectores.cwes_validos(v.get("cwes"))}
        for v in bajar_json(KEV, 50 * MB)["vulnerabilities"] if lectores.es_cve(v.get("cveID"))
    ]
    exigir(filas, 1000, "kev")
    conexion.execute(text("DELETE FROM kev"))
    conexion.execute(text("INSERT INTO kev (cve_id, agregada, ransomware, cwes) VALUES (:c, :f, :r, :w) "
        "ON CONFLICT DO NOTHING"), filas)
    return {}


def sincronizar_epss(conexion, marca: dict) -> dict:
    cves = conexion.execute(text(
        "SELECT cve_id FROM reglas UNION SELECT cve_id FROM consultas_cve WHERE encontrada "
        "UNION SELECT cve_id FROM avisos_paquetes UNION SELECT cve_id FROM parches_windows ORDER BY 1"
    )).scalars().all()
    if not cves:
        raise ValueError("Todavía no hay CVE para pedir su EPSS")
    filas = []
    for i in range(0, len(cves), 100):
        datos = bajar_json(f"{EPSS}?limit=100&cve={','.join(cves[i:i + 100])}", 5 * MB)["data"]
        filas += [{"c": d["cve"], "p": float(d["epss"]), "f": d.get("date")}
                  for d in datos if lectores.es_cve(d.get("cve"))]
        time.sleep(0.2)
    exigir(filas, 1, "epss")
    conexion.execute(text("DELETE FROM epss"))
    conexion.execute(text("INSERT INTO epss VALUES (:c, :p, :f) ON CONFLICT DO NOTHING"), filas)
    return {}


FUENTES = {
    "kev": ("CISA KEV", sincronizar_kev),
    "mozilla": ("Avisos de Mozilla", sincronizar_mozilla),
    "debian": ("Debian Security Tracker", sincronizar_debian),
    "ubuntu": ("Ubuntu (OSV)", sincronizar_ubuntu),
    "redhat": ("Red Hat (OSV)", sincronizar_redhat),
    "msrc": ("Microsoft MSRC", sincronizar_msrc),
    "office": ("Notas de seguridad de Office", sincronizar_office),
    "dotnet": ("Versiones de .NET", sincronizar_dotnet),
    "zoom": ("Boletines de Zoom", sincronizar_zoom),
    "comprobados": ("Comprobados a mano", sincronizar_comprobados),
    "nvd": ("NVD", sincronizar_nvd),
    "cvelist": ("CVE List", sincronizar_cvelist),
    "epss": ("FIRST EPSS", sincronizar_epss),
}


def actualizar(central, fallidas: dict, cada: timedelta = CADA) -> None:
    ahora = datetime.now(timezone.utc)
    for fuente, (nombre, funcion) in FUENTES.items():
        with central.begin() as c:
            c.execute(text(
                "INSERT INTO fuentes (fuente_id, nombre, cobertura_desde) VALUES (:f, :n, :d) "
                "ON CONFLICT (fuente_id) DO NOTHING"
            ), {"f": fuente, "n": nombre, "d": None if fuente in ("kev", "epss") else DESDE})
            ultimo, marca = c.execute(
                text("SELECT ultimo_exito, marca FROM fuentes WHERE fuente_id = :f"), {"f": fuente}
            ).one()
        reciente = ahora - fallidas.get(fuente, ahora - CADA) < REINTENTO and cada == CADA
        ampliado = fuente in ("cvelist", "nvd") and (marca or {}).get("catalogo") != CATALOGO
        if (ultimo and ahora - ultimo < cada and not ampliado) or reciente:
            continue
        log.info("Sincronizando %s", fuente)
        inicio = time.monotonic()
        try:
            with central.begin() as c:
                nueva = funcion(c, marca or {})
                c.execute(
                    text("UPDATE fuentes SET ultimo_exito = now(), ultimo_error = NULL, "
                         "error_en = NULL, marca = CAST(:m AS jsonb) "
                         "WHERE fuente_id = :f"),
                    {"m": json.dumps(nueva), "f": fuente},
                )
        except Exception as error:
            log.exception("Falló %s; quedan los datos anteriores", fuente)
            fallidas[fuente] = ahora
            with central.begin() as c:
                c.execute(text("UPDATE fuentes SET ultimo_error = :t, error_en = now() "
                               "WHERE fuente_id = :f"),
                          {"t": f"{type(error).__name__}: {error}"[:200], "f": fuente})
        else:
            fallidas.pop(fuente, None)
            log.info("Listo %s en %.0f s", fuente, time.monotonic() - inicio)


# ---------- cola de búsquedas ----------

def consultar_cve(conexion, cve: str) -> None:
    """Pregunta por un CVE y lo guarda. Si la fuente falla, levanta y no guarda nada."""
    try:
        registro = bajar_json(CVE_API + cve, 5 * MB)
    except OSError as error:
        if getattr(error, "code", None) != 404:
            raise
        registro = None
    ahora = datetime.now(timezone.utc)
    datos = None
    if registro is not None:
        meta = registro.get("cveMetadata") or {}
        cna = (registro.get("containers") or {}).get("cna") or {}
        if meta.get("cveId") != cve:
            raise ValueError("La respuesta no es del CVE pedido")
        descripciones = cna.get("descriptions") or [{}]
        datos = {
            "estado": str(meta.get("state"))[:20],
            "publicada": str(meta.get("datePublished", ""))[:10] or None,
            "descripcion": str(descripciones[0].get("value", ""))[:4000],
            "fuente": "CVE List",
        }
        guardar_detalle(conexion, registro)
        _, reglas = lectores.leer_cve(registro)
        if reglas:
            guardar(conexion, "cvelist", cve, reglas)
        try:
            for d in bajar_json(f"{EPSS}?cve={cve}", MB)["data"]:
                conexion.execute(text(
                    "INSERT INTO epss VALUES (:c, :p, :f) ON CONFLICT (cve_id) "
                    "DO UPDATE SET probabilidad = :p, fecha = :f"
                ), {"c": cve, "p": float(d["epss"]), "f": d.get("date")})
        except (OSError, ValueError, KeyError):
            # Sin EPSS el dato queda vacío; no invalida lo que dijo CVE List.
            log.warning("No se pudo consultar EPSS de %s", cve)
    conexion.execute(text(
        "INSERT INTO consultas_cve VALUES (:c, :e, CAST(:d AS jsonb), :a, :v) "
        "ON CONFLICT (cve_id) DO UPDATE SET encontrada = :e, datos = CAST(:d AS jsonb),"
        " consultada = :a, vence = :v"
    ), {"c": cve, "e": registro is not None, "d": json.dumps(datos), "a": ahora,
        # "No encontrado" vence a las 24 horas; lo encontrado, a la semana.
        "v": ahora + (timedelta(days=7) if registro is not None else timedelta(hours=24))})


def atender_cola(central, usuarios, actualizar_ya: threading.Event | None = None) -> int:
    with usuarios.connect() as c:
        pendientes = c.execute(text(
            "SELECT cve_id FROM cola_busquedas WHERE estado = 'pendiente' "
            "GROUP BY cve_id ORDER BY min(creada) LIMIT 20"
        )).scalars().all()
    if "ACTUALIZAR" in pendientes and actualizar_ya:
        actualizar_ya.set()
        with usuarios.begin() as c:
            c.execute(text("UPDATE cola_busquedas SET estado = 'resuelto', resuelta = now() "
                           "WHERE cve_id = 'ACTUALIZAR' AND estado = 'pendiente'"))
    for cve in [p for p in pendientes if p != "ACTUALIZAR"]:
        try:
            with central.begin() as c:
                vigente = c.execute(
                    text("SELECT 1 FROM consultas_cve WHERE cve_id = :c AND vence > now()"),
                    {"c": cve},
                ).first()
                if not vigente:
                    consultar_cve(c, cve)
            estado = "resuelto"
        except Exception:
            log.exception("No se pudo consultar %s", cve)
            estado = "error"
        with usuarios.begin() as c:
            c.execute(text(
                "UPDATE cola_busquedas SET estado = :e, resuelta = now() "
                "WHERE cve_id IN :c AND estado = 'pendiente'"
            ).bindparams(bindparam("c", expanding=True)), {"e": estado, "c": [cve]})
    return len(pendientes)


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    central, usuarios = motor(CENTRAL, "sync"), motor(USUARIOS, "sync")
    fallidas: dict = {}
    if "--una-vez" in sys.argv:
        actualizar(central, fallidas)
        atender_cola(central, usuarios)
        sys.exit(1 if fallidas else 0)

    # La cola va en otro hilo: la primera carga tarda y no puede frenar las búsquedas.
    pedido = threading.Event()

    def cola():
        while True:
            try:
                atender_cola(central, usuarios, pedido)
            except Exception:
                log.exception("Falló la cola")
            time.sleep(5)

    threading.Thread(target=cola, daemon=True).start()
    cada = CADA
    while True:
        try:
            actualizar(central, fallidas, cada)
        except Exception:
            log.exception("Falló la actualización")
        # "Actualizar ahora": todo lo que tenga más de 10 minutos.
        cada = timedelta(minutes=10) if pedido.wait(60) else CADA
        pedido.clear()


if __name__ == "__main__":
    main()
