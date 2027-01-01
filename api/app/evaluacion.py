"""Motor de estados. Funciones puras: reciben las reglas ya leídas de la base.

Cada regla dice algo sobre un CVE y da True (afecta), False (no afecta) o None
(no se puede saber). Basta un True para que afecte. Sin ningún True, un False
alcanza para descartarlo. Si solo hay None, es "no lo sé".
"""
import re
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone

from app import versiones
from app.catalogo import PRODUCTOS, Reconocido, reconocer
from app.soporte import OFFICE, SIN_SOPORTE, soporte
from app.idioma import tr

ALERTA = "alerta"
DESACTUALIZADO = "desactualizado"
NO_SE = "no_lo_se"
SIN_FALLAS = "sin_fallas_conocidas"
_PEOR_PRIMERO = [ALERTA, DESACTUALIZADO, NO_SE, SIN_FALLAS]

VIGENCIA_FUENTE = timedelta(hours=72)
_OFFICE = re.compile(r"microsoft office [\w ]*?(2016|2019|2021)\b", re.I)

# Fuentes que tienen que estar al día para poder decir "sin fallas conocidas".
FUENTES_FABRICANTE = {
    "chrome": ("cvelist",),
    "edge": ("msrc",),
    "firefox": ("mozilla",),
    "7zip": ("cvelist", "nvd"),
    "reader": ("cvelist", "nvd"),
    "thunderbird": ("mozilla",),
    "postgresql": ("cvelist",),
    "apache": ("cvelist",),
    "nginx": ("cvelist",),
    "winrar": ("cvelist", "nvd"),
    "notepad": ("cvelist",),
    "zoom": ("cvelist", "nvd", "zoom"),
    "teamviewer": ("cvelist", "nvd"),
    "anydesk": ("cvelist", "nvd"),
    "libreoffice": ("cvelist", "nvd"),
    "vlc": ("cvelist", "nvd"),
    "dotnet": ("cvelist", "dotnet"),
    "java": ("cvelist",),
    "office": ("office",),
}
# En estos, `paquete` dice para qué sistema es la regla (None = todos). El número es cuántos
# segmentos de la versión identifican una rama con correcciones propias; 0 = una sola rama.
CON_SISTEMA = {"zoom": 0, "anydesk": 0, "teamviewer": 1, "libreoffice": 2, "vlc": 1, "dotnet": 1,
               "java": 1}
_SOLO_WINDOWS = ("reader", "office")
# Segmentos mínimos: "124" no alcanza para saber qué compilación de Chrome es.
_SEGMENTOS = {"chrome": 4, "edge": 4, "reader": 3, "postgresql": 2, "apache": 3, "nginx": 3,
              "winrar": 2, "zoom": 3, "teamviewer": 2, "anydesk": 3, "libreoffice": 3, "vlc": 3,
              "dotnet": 3, "office": 4}
_DISTROS = {
    ("ubuntu", "20.04"), ("ubuntu", "22.04"), ("ubuntu", "24.04"), ("ubuntu", "26.04"),
    ("debian", "11"), ("debian", "12"), ("debian", "13"),
}


@dataclass(frozen=True)
class Regla:
    cve: str
    fuente: str
    tipo: str                    # rango, exacta, corregida, sin_corregir, no_afecta, sin_dato
    producto: str
    paquete: str | None = None   # paquete de distro; en Firefox release/esr; en Reader la rama
    ecosistema: str | None = None  # "debian:12"; None = versión del fabricante
    desde: str | None = None
    hasta: str | None = None
    hasta_incluye: bool = False
    publicada: str | None = None


@dataclass(frozen=True)
class Programa:
    nombre: str
    version: str | None
    origen: str | None = None    # fabricante, distro, snap, flatpak
    sistema: str | None = None   # windows, ubuntu, debian
    version_sistema: str | None = None


@dataclass
class Falla:
    cve: str
    corrige: str | None
    fuente: str
    publicada: str | None
    en_kev: bool = False
    epss: float | None = None


@dataclass
class Resultado:
    estado: str
    producto: str | None = None
    version: str | None = None
    fallas: list[Falla] = field(default_factory=list)
    inciertas: list[str] = field(default_factory=list)
    motivos: list[str] = field(default_factory=list)
    fuentes: dict[str, datetime | None] = field(default_factory=dict)


@dataclass
class Datos:
    """Lo que se leyó de la base central para un lote de programas."""
    reglas: list[Regla]
    fuentes: dict[str, datetime | None]        # fuente -> último éxito
    kev: set[str] = field(default_factory=set)
    epss: dict[str, float] = field(default_factory=dict)

    def __post_init__(self):
        self.por_producto: dict[tuple, list[Regla]] = defaultdict(list)
        for r in self.reglas:
            self.por_producto[(r.producto, r.ecosistema)].append(r)


def peor(estados) -> str:
    estados = set(estados)
    return next((e for e in _PEOR_PRIMERO if e in estados), NO_SE)


def ecosistema_de(programa: Programa, que: Reconocido) -> tuple[str | None, str | None]:
    """(ecosistema, motivo). Ecosistema None sin motivo = versión del fabricante."""
    sistema = (programa.sistema or "").lower()
    origen = (programa.origen or "").lower()
    if sistema == "windows":
        return None, None
    if sistema not in ("ubuntu", "debian"):
        return None, tr("No se sabe en qué sistema está instalado")
    if que.producto in _SOLO_WINDOWS:
        return None, tr("{programa} solo se evalúa en Windows", programa=PRODUCTOS[que.producto])
    if origen in ("fabricante", "snap", "flatpak"):
        return None, None
    if origen != "distro":
        return None, tr("No se sabe cómo se instaló (distribución o fabricante)")
    version = (programa.version_sistema or "").strip()
    version = version.split(".")[0] if sistema == "debian" else version[:5]
    if (sistema, version) not in _DISTROS:
        return None, tr("No hay datos de avisos para {sistema} {version}", sistema=sistema, version=programa.version_sistema or tr("(sin versión)"))
    if que.paquete is None:
        return None, tr("No se reconoce el paquete de la distribución")
    if sistema == "ubuntu" and que.paquete == "firefox" and "snap" in (programa.version or ""):
        return None, tr("Es el paquete puente a snap: falta la versión del snap")
    return f"{sistema}:{version}", None


def _en_rango(v, r: Regla) -> bool | None:
    desde = versiones.numerica(r.desde) if r.desde else None
    hasta = versiones.numerica(r.hasta) if r.hasta else None
    if (r.desde and desde is None) or (r.hasta and hasta is None):
        return None
    if desde and v < desde:
        return False
    if hasta and (v > hasta or (v == hasta and not r.hasta_incluye)):
        return False
    return True


def _rama_reader(v) -> str:
    # Las ramas clásicas usan compilaciones 30000+ (20.005.30514); la continua, 2xxxx.
    return "classic" if v[2] >= 30000 else "continuous"


def _por_ramas(v, reglas: list[Regla]) -> bool | None:
    """Varias versiones corregidas, una por rama (Chrome estable extendida, Edge)."""
    fijas = [versiones.numerica(r.hasta) for r in reglas]
    if not fijas or any(f is None for f in fijas):
        return None
    misma = [f for f in fijas if f[0] == v[0]]
    if misma:
        return v < max(misma)
    return v < max(fijas)


def _ramas_vigentes(reglas: list[Regla], largo: int) -> dict[tuple, str]:
    """Hasta qué fecha el fabricante siguió nombrando cada rama en avisos nuevos."""
    ultimo: dict[tuple, str] = {}
    for r in reglas:
        # Un CVE viejo publicado años después no prueba que la rama siga viva.
        if not r.publicada or int(r.publicada[:4]) - int(r.cve[4:8]) > 1:
            continue
        if r.desde and (d := versiones.numerica(r.desde)):
            ultimo[d[:largo]] = max(ultimo.get(d[:largo], ""), r.publicada)
    return ultimo


def _con_ramas(v, reglas: list[Regla], sistema: str, largo: int, vigentes: dict) -> bool | None:
    """Rangos por rama. Que un aviso no nombre una rama solo la descarta si seguía con soporte."""
    reglas = [r for r in reglas if r.paquete in (None, sistema)]
    if not reglas:
        return False            # es de otro sistema

    def juicio(r: Regla) -> bool | None:
        if r.tipo == "rango":
            return _en_rango(v, r)
        if r.tipo == "no_afecta":
            return False
        if r.tipo == "corregida":
            # Dice desde cuál está corregido, no si lo anterior estaba afectado.
            fija = versiones.numerica(r.hasta)
            return False if fija and v >= fija else None
        return True if r.tipo == "exacta" and versiones.numerica(r.desde) == v else None

    def de_la_rama(r: Regla) -> bool:
        return any((n := versiones.numerica(t)) and n[:largo] == v[:largo]
                   for t in (r.desde, r.hasta) if t)

    propias = [r for r in reglas if de_la_rama(r)]
    juicios = [juicio(r) for r in propias or reglas]
    if True in juicios:
        return True
    if propias:
        return False if False in juicios else None
    if any(r.tipo == "no_afecta" for r in reglas):
        return False
    topes = [versiones.numerica(r.hasta) for r in reglas if r.tipo == "rango" and r.hasta]
    if topes and None not in topes and v > max(topes):
        return False
    anuncio = min((r.publicada for r in reglas if r.publicada), default=None)
    return False if anuncio and vigentes.get(v[:largo], "") >= anuncio else None


def _office(v, reglas: list[Regla], linea: str | None) -> bool | None:
    """Cada línea de Office (la dice la compilación instalada) tiene su propia corrección."""
    fijas = [n for r in reglas if r.hasta and (n := versiones.numerica(r.hasta))]
    if not fijas:
        return None
    misma = [versiones.numerica(r.hasta) for r in reglas if linea and r.paquete == linea]
    if misma:
        if v in misma or v > max(misma):
            return False
        return True if v < min(misma) else None
    if v[2] > max(f[2] for f in fijas):
        # Más nueva que la corrección. Si Microsoft nunca la nombró puede ser de prueba.
        return False if linea else None
    # Una línea de Microsoft 365 que ya no recibe correcciones quedó afectada. Las de volumen
    # (2019, 2021, 2024) tienen su propio soporte: si no las nombran, no se sabe.
    return True if linea and not linea.endswith("volumen") else None


def _firefox(v, esr: bool, reglas: list[Regla], fin_esr: dict[int, str]) -> bool | None:
    de_esr = [(versiones.numerica(r.hasta), r) for r in reglas if r.paquete == "esr"]
    normales = [(versiones.numerica(r.hasta), r) for r in reglas if r.paquete == "release"]
    if any(f is None for f, _ in de_esr + normales):
        return None
    if not esr:
        if normales:
            return v < max(f for f, _ in normales)
        # Solo se corrigió en ESR: una versión más nueva que esas ramas no la tiene.
        return False if de_esr and v[0] > max(f[0] for f, _ in de_esr) else None
    misma = [f for f, _ in de_esr if f[0] == v[0]]
    if misma:
        return v < max(misma)
    todas = de_esr + normales
    if all(f[0] < v[0] for f, _ in todas):
        return False
    # No hay corrección para esta rama. Si seguía con soporte, no le afectaba;
    # si ya no tenía soporte, Mozilla no lo dice.
    anuncio = min((r.publicada for _, r in todas if r.publicada), default=None)
    fin = fin_esr.get(v[0])
    return False if anuncio and fin and anuncio <= fin else None


def _regla_fabricante(v, r: Regla, producto: str) -> bool | None:
    if producto == "reader" and r.paquete and r.paquete != _rama_reader(v):
        return False
    if r.tipo == "no_afecta":
        return False
    if r.tipo == "rango":
        hasta = versiones.numerica(r.hasta) if r.hasta else None
        # Un tope de una rama de Reader no dice nada sobre la otra.
        if producto == "reader" and not r.paquete and hasta and _rama_reader(hasta) != _rama_reader(v):
            return None
        return _en_rango(v, r)
    if r.tipo == "exacta":
        x = versiones.numerica(r.desde)
        return True if x is not None and v == x else None
    return None


def _regla_distro(version: str, r: Regla) -> bool | None:
    if r.tipo == "sin_corregir":
        return True
    if r.tipo == "no_afecta":
        return False
    if r.tipo == "corregida":
        c = versiones.comparar_dpkg(version, r.hasta)
        return None if c is None else c < 0
    return None


def _fines_esr(reglas: list[Regla]) -> dict[int, str]:
    """Hasta cuándo se publicaron avisos para cada rama ESR.

    Una rama con avisos en los últimos 90 días se considera con soporte.
    """
    ultimo: dict[int, str] = {}
    for r in reglas:
        if r.paquete == "esr" and r.publicada and (f := versiones.numerica(r.hasta)):
            ultimo[f[0]] = max(ultimo.get(f[0], ""), r.publicada)
    if not ultimo:
        return {}
    corte = (date.fromisoformat(max(ultimo.values())) - timedelta(days=90)).isoformat()
    return {rama: "9999-12-31" if fin >= corte else fin for rama, fin in ultimo.items()}


def _sin_avisos(ecosistema: str, reglas: list[Regla], hoy: date) -> str | None:
    """Por qué la falta de avisos de una distribución no prueba nada, si es el caso."""
    sistema, version = ecosistema.split(":")
    if soporte(sistema, version, hoy)[0] == SIN_SOPORTE:
        return tr("{sistema} {version} ya no tiene soporte: sus avisos pueden estar incompletos", sistema=sistema, version=version)
    ultimo = max((r.publicada for r in reglas if r.publicada), default=None)
    if ultimo and hoy - date.fromisoformat(ultimo) > timedelta(days=365):
        return tr("{sistema} {version} no publica avisos de este paquete desde {ultimo}", sistema=sistema, version=version, ultimo=ultimo)
    return None


def evaluar(programa: Programa, datos: Datos, ahora: datetime | None = None) -> Resultado:
    ahora = ahora or datetime.now(timezone.utc)
    que = reconocer(programa.nombre)
    if que is None:
        motivo = tr("Programa no reconocido")
        if (m := _OFFICE.match(programa.nombre or "")) and OFFICE[m[1]] < ahora.date():
            motivo = tr("Office {n} terminó su soporte el {fecha}", n=m[1], fecha=f"{OFFICE[m[1]]:%d/%m/%Y}")
        return Resultado(NO_SE, motivos=[motivo], version=programa.version)
    res = Resultado(NO_SE, producto=que.producto, version=programa.version)
    sin_soporte = None
    if que.producto == "office" and (m := _OFFICE.match(programa.nombre)) and OFFICE[m[1]] < ahora.date():
        sin_soporte = tr("Office {n} terminó su soporte el {fecha}", n=m[1], fecha=f"{OFFICE[m[1]]:%d/%m/%Y}")
        res.motivos.append(sin_soporte)

    ecosistema, motivo = ecosistema_de(programa, que)
    if motivo:
        res.motivos.append(motivo)
        return res
    if not (programa.version or "").strip():
        res.motivos.append(tr("Falta la versión instalada"))
        return res

    reglas = datos.por_producto.get((que.producto, ecosistema), [])
    esr = que.esr
    if ecosistema:
        necesarias = (ecosistema.split(":")[0],)
        reglas = [r for r in reglas if r.paquete == que.paquete]
        version = programa.version.strip()
        if versiones.partes_dpkg(version) is None:
            res.motivos.append(tr("No se puede leer la versión '{v}'", v=version[:40]))
            return res
        v = None
    else:
        necesarias = FUENTES_FABRICANTE[que.producto]
        texto = programa.version.strip()
        # El instalador de PostgreSQL en Windows agrega "-1" de empaquetado.
        if (programa.sistema or "").lower() != "windows" or que.producto == "postgresql":
            texto = texto.split("-")[0]   # revisión del empaquetado: 138.0.7204.96-1
        if que.producto == "firefox" and texto.lower().endswith("esr"):
            texto, esr = texto[:-3], True
        if que.producto in CON_SISTEMA or que.producto == "office":
            texto = versiones.instalada(que.producto, programa.nombre, texto)
        v = versiones.numerica(texto, _SEGMENTOS.get(que.producto, 1))
        if v is None:
            res.motivos.append(tr("No se puede leer la versión '{v}'", v=programa.version[:40]))
            return res

    res.fuentes = {f: datos.fuentes.get(f) for f in necesarias}
    viejas = [f for f, t in res.fuentes.items() if t is None or ahora - t > VIGENCIA_FUENTE]

    fines = _fines_esr(reglas) if que.producto == "firefox" else {}
    largo = CON_SISTEMA.get(que.producto, 0)
    vigentes = _ramas_vigentes(reglas, largo) if largo else {}
    linea = next((r.paquete for r in reglas if r.hasta and versiones.numerica(r.hasta)[2] == v[2]),
                 None) if que.producto == "office" else None
    sistema = "windows" if (programa.sistema or "").lower() == "windows" else "linux"
    por_cve: dict[str, list[Regla]] = defaultdict(list)
    for r in reglas:
        por_cve[r.cve].append(r)

    for cve, propias in por_cve.items():
        # NVD le adjudica a Chrome fallas de ChromeOS. Para Chrome solo completa lo que
        # CVE List (publicada por Google) reconoce como de Chrome.
        if que.producto == "chrome" and all(r.fuente == "nvd" for r in propias):
            continue
        # Las versiones publicadas de .NET traen también las fallas de ASP.NET Core y del SDK.
        if que.producto == "dotnet" and all(r.fuente == "dotnet" for r in propias):
            continue
        if ecosistema:
            juicios = [(_regla_distro(programa.version.strip(), r), r) for r in propias]
        elif que.producto == "firefox":
            juicios = [(_firefox(v, esr, propias, fines), propias[0])]
        elif que.producto == "office":
            juicios = [(_office(v, propias, linea), propias[0])]
        elif que.producto in CON_SISTEMA:
            propias = sorted(propias, key=lambda r: r.fuente == "nvd")
            juicios = [(_con_ramas(v, propias, sistema, largo, vigentes), propias[0])]
        else:
            fijas = [r for r in propias if r.tipo == "corregida"]
            juicios = [(_regla_fabricante(v, r, que.producto), r)
                       for r in propias if r.tipo != "corregida"]
            if fijas:
                juicios.append((_por_ramas(v, fijas), fijas[0]))
        # Si el fabricante y NVD coinciden, se cita al fabricante.
        afectan = sorted((r for j, r in juicios if j is True), key=lambda r: r.fuente == "nvd")
        if afectan:
            res.fallas.append(Falla(
                cve, _corrige(v, propias, ecosistema, que.producto, esr, sistema, linea), afectan[0].fuente,
                afectan[0].publicada, cve in datos.kev, datos.epss.get(cve),
            ))
        elif not any(j is False for j, _ in juicios):
            res.inciertas.append(cve)

    abandonada = _sin_avisos(ecosistema, reglas, ahora.date()) if ecosistema else None
    if abandonada:
        res.motivos.append(abandonada)
    abandonada = abandonada or sin_soporte
    if que.producto in CON_SISTEMA and por_cve:
        # Recién agregado al catálogo: todavía no llegaron los datos de todas sus fuentes.
        faltan = set(necesarias) - {r.fuente for r in reglas}
        if faltan:
            abandonada = tr("Fuente sin actualizar: {fuente}", fuente=", ".join(sorted(faltan)))
            res.motivos.append(abandonada)
    res.fallas.sort(key=lambda f: (not f.en_kev, -(f.epss or 0), f.cve))
    res.inciertas.sort()
    if viejas:
        res.motivos.append(tr("Fuente sin actualizar: {fuente}", fuente=", ".join(viejas)))
    if res.inciertas:
        res.motivos.append(tr("{n} CVE con datos insuficientes para esta versión", n=len(res.inciertas)))

    if res.fallas:
        res.estado = ALERTA if any(f.en_kev for f in res.fallas) else DESACTUALIZADO
        t = datos.fuentes.get("kev")
        if res.estado == DESACTUALIZADO and (t is None or ahora - t > VIGENCIA_FUENTE):
            res.motivos.append(tr("No se sabe si alguna está en CISA KEV"))
    elif not viejas and not res.inciertas and not abandonada:
        # Ni un solo aviso para este programa o paquete: no hubo contra qué comparar.
        if not por_cve:
            res.motivos.append(tr("No hay datos cargados para este programa"))
        else:
            res.estado = SIN_FALLAS
    return res


def _corrige(v, reglas, ecosistema, producto, esr, sistema, linea) -> str | None:
    """Versión que corrige ese CVE en la rama instalada, si la fuente la dice."""
    if ecosistema:
        return next((r.hasta for r in reglas if r.tipo == "corregida"), None)
    if producto == "firefox":
        reglas = [r for r in reglas if r.paquete == ("esr" if esr else "release")]
    if producto == "reader":
        reglas = [r for r in reglas if not r.paquete or r.paquete == _rama_reader(v)]
    if producto in CON_SISTEMA:
        reglas = [r for r in reglas if r.paquete in (None, sistema)]
    topes = [(versiones.numerica(r.hasta), r.hasta) for r in reglas
             if r.hasta and not r.hasta_incluye]
    topes = [(n, t) for n, t in topes if n and n > v]
    if producto == "office":
        # La de su propio canal; si ya no recibe correcciones, la más nueva.
        misma = [(versiones.numerica(r.hasta), r.hasta) for r in reglas if r.paquete == linea]
        return (min(misma) if misma else max(topes))[1] if topes else None
    misma = [x for x in topes if x[0][0] == v[0]]
    return min(misma or topes)[1] if topes else None


def juzgar_cve(programa: Programa, resultado: Resultado, datos: Datos, cve: str,
               ahora: datetime | None = None) -> str | None:
    """¿Este CVE afecta a este programa? "afecta", "no_afecta", "no_lo_se" o
    None si el CVE es de otro producto. `resultado` es el de `evaluar`.

    Para descartar hace falta una regla de ese CVE para lo instalado: que el
    CVE no aparezca en una lista no alcanza.
    """
    ahora = ahora or datetime.now(timezone.utc)
    que = reconocer(programa.nombre)
    if que is None:
        return NO_SE
    if not any(r.cve == cve and r.producto == que.producto for r in datos.reglas):
        # Edge usa Chromium: que Microsoft no se haya pronunciado sobre un CVE de Chrome
        # no lo descarta.
        if que.producto == "edge" and any(
                r.cve == cve and r.producto == "chrome" and r.fuente == "cvelist"
                for r in datos.reglas):
            return NO_SE
        return None
    if any(f.cve == cve for f in resultado.fallas):
        return "afecta"
    ecosistema, motivo = ecosistema_de(programa, que)
    propias = [r for r in datos.por_producto.get((que.producto, ecosistema), [])
               if r.cve == cve and (not ecosistema or r.paquete == que.paquete)]
    if motivo or not propias or cve in resultado.inciertas:
        return NO_SE
    if que.producto == "chrome" and all(r.fuente == "nvd" for r in propias):
        return NO_SE
    if que.producto == "dotnet" and all(r.fuente == "dotnet" for r in propias):
        return NO_SE
    # Sin fuentes consultadas (versión ilegible o vacía) o vencidas: no se descarta.
    if not resultado.fuentes or any(
            t is None or ahora - t > VIGENCIA_FUENTE for t in resultado.fuentes.values()):
        return NO_SE
    return "no_afecta"
