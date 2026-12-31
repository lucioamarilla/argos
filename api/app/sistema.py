"""Parches del sistema operativo.

Windows: la revisión instalada contra la que corrige cada falla según Microsoft.
Linux: cada paquete contra los avisos de su distribución, con el orden de versiones
propio (dpkg o rpm). En el kernel cuenta el que está en uso, no el instalado.
"""
import re
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from functools import cmp_to_key

from sqlalchemy import Connection, text

from app import versiones
from app.evaluacion import ALERTA, DESACTUALIZADO, NO_SE, SIN_FALLAS, VIGENCIA_FUENTE
from app.soporte import SIN_SOPORTE, soporte
from app.idioma import N_, tr

_REVISION = re.compile(r"10\.0\.(\d{5})\.(\d{1,6})")
# Paquetes fuente que son un kernel. linux-firmware o linux-base no lo son.
_KERNEL = re.compile(r"linux(-(hwe|aws|azure|gcp|gke|gkeop|oem|oracle|raspi|lowlatency|kvm|nvidia|"
                     r"ibm|realtime|intel|riscv|xilinx)([-.][\w.-]+)?)?")
_DISTROS = {"ubuntu": ("22.04", "24.04", "26.04"), "debian": ("12", "13"),
            "rhel": ("8", "9", "10")}
NOMBRES = {"ubuntu": "Ubuntu", "debian": "Debian", "rhel": "Red Hat Enterprise Linux",
           "windows 10": "Windows 10", "windows 11": "Windows 11", "windows": "Windows",
           "windows server": "Windows Server", "rocky": "Rocky Linux",
           "almalinux": "AlmaLinux", "centos": "CentOS Linux"}
ANTIGUEDAD_WINDOWS = timedelta(days=120)


@dataclass(frozen=True)
class Maquina:
    sistema: str
    version: str
    compilacion: str | None = None
    kernel_paquete: str | None = None
    paquetes: tuple[tuple[str, str], ...] = ()


@dataclass
class Hallazgo:
    cve: str
    paquete: str | None
    instalada: str
    corrige: str | None
    en_kev: bool = False
    epss: float | None = None

    @property
    def requiere_pro(self) -> bool:
        """La corrección existe, pero solo llega con Ubuntu Pro (versiones "esm")."""
        return "esm" in (self.corrige or "")

    @property
    def actualizable(self) -> bool:
        return self.corrige is not None and not self.requiere_pro


@dataclass
class Sistema:
    estado: str = NO_SE
    nombre: str = N_("Sistema sin dato")
    familia: str | None = None               # windows o linux
    ecosistemas: tuple = ()                  # ("ubuntu:24.04",) o (producto, compilación)
    fallas: dict[str, Hallazgo] = field(default_factory=dict)
    motivos: list[str] = field(default_factory=list)
    reiniciar: bool = False
    evaluado: bool = False                   # hubo datos contra los que comparar
    confiable: bool = False                  # alcanza para descartar

    @property
    def ordenadas(self) -> list[Hallazgo]:
        return sorted(self.fallas.values(), key=lambda f: (
            not f.en_kev, not f.actualizable, -(f.epss or 0), f.cve))


def _limpio(sistema: str | None) -> str:
    return " ".join((sistema or "").lower().split())


def _fuente(paquete: str, version: str) -> tuple[str | None, str]:
    """El paquete fuente con el que la distribución publica sus avisos."""
    if paquete.startswith(("linux-meta", "linux-restricted")):
        return None, version
    if re.fullmatch(r"linux-signed-(amd64|arm64|i386)", paquete):      # Debian: 6.1.1+2 = 6.1.1-2
        return "linux", re.sub(r"\+(\d+)$", r"-\1", version)
    if re.match(r"linux-(main-)?signed", paquete):                     # Ubuntu
        return re.sub(r"^linux-(main-)?signed", "linux", paquete), re.sub(r"\+\d+$", "", version)
    return paquete, version


def _agrupar(maquina: Maquina, es_rpm: bool) -> tuple[dict, set, list]:
    """(paquete -> versión a evaluar, kernels con una más nueva instalada, motivos)."""
    comparar = versiones.comparar_rpm if es_rpm else versiones.comparar_dpkg
    orden = cmp_to_key(lambda a, b: comparar(a, b) or 0)
    instaladas: dict[str, set] = {}
    for paquete, version in maquina.paquetes:
        fuente, version = _fuente(paquete, version)
        if fuente:
            instaladas.setdefault(fuente, set()).add(version)

    es_kernel = (lambda n: n.startswith("kernel")) if es_rpm else (lambda n: bool(_KERNEL.fullmatch(n)))
    en_uso = maquina.kernel_paquete
    if en_uso and not es_rpm:
        en_uso = re.sub(r"\+\d+$", "", en_uso)
        if re.search(r"\+\d+$", maquina.kernel_paquete) and "~" not in en_uso and "-" not in en_uso:
            en_uso = re.sub(r"\+(\d+)$", r"-\1", maquina.kernel_paquete)
    kernels = [n for n in instaladas if es_kernel(n)]
    corriendo = {n for n in kernels if en_uso in instaladas[n]}

    elegidas, pendientes, motivos = {}, {}, []
    for nombre, lista in instaladas.items():
        mayor = max(lista, key=orden)
        if nombre in kernels and corriendo:
            if nombre not in corriendo:
                continue                        # un kernel instalado que no se usa
            elegidas[nombre] = en_uso
            if comparar(en_uso, mayor) == -1:
                pendientes[nombre] = mayor
        else:
            elegidas[nombre] = mayor
    if kernels and not corriendo:
        motivos.append(tr("No se sabe qué kernel está en uso"))
    return elegidas, pendientes, motivos


def _evaluar_linux(res: Sistema, maquina: Maquina, distro: str, avisos: dict, cache: dict) -> None:
    es_rpm = distro == "rhel"
    comparar = versiones.comparar_rpm if es_rpm else versiones.comparar_dpkg
    elegidas, pendientes, motivos = _agrupar(maquina, es_rpm)
    res.motivos += motivos
    ilegibles = 0
    for paquete, version in elegidas.items():
        clave = (res.ecosistemas, paquete, version, pendientes.get(paquete))
        if clave not in cache:
            halladas, reinicio, malas = [], False, 0
            por_cve = {}
            for ecosistema in res.ecosistemas:          # el más específico primero
                for cve, corregida in avisos.get((ecosistema, paquete), ()):
                    por_cve.setdefault(cve, corregida)
            for cve, corregida in por_cve.items():
                if corregida is not None:
                    orden = comparar(version, corregida)
                    if orden is None:
                        malas += 1
                        continue
                    if orden >= 0:
                        continue
                    nueva = pendientes.get(paquete)
                    reinicio |= bool(nueva) and comparar(nueva, corregida) in (0, 1)
                halladas.append((cve, corregida))
            cache[clave] = halladas, reinicio, malas
        halladas, reinicio, malas = cache[clave]
        res.reiniciar |= reinicio
        ilegibles += malas
        for cve, corregida in halladas:
            anterior = res.fallas.get(cve)
            if anterior is None or (anterior.corrige is None and corregida):
                res.fallas[cve] = Hallazgo(cve, paquete, version, corregida)
    if ilegibles:
        res.motivos.append(tr("{n} avisos con versiones que no se pueden comparar", n=ilegibles))


def _cargar_avisos(central: Connection, maquinas) -> dict:
    ecosistemas, paquetes = set(), set()
    for maquina, res in maquinas:
        if res.familia == "linux" and res.ecosistemas:
            ecosistemas.update(res.ecosistemas)
            paquetes.update(f for p, v in maquina.paquetes if (f := _fuente(p, v)[0]))
    avisos: dict = {}
    if paquetes:
        for e, p, cve, corregida in central.execute(text(
            "SELECT ecosistema, paquete, cve_id, corregida FROM avisos_paquetes "
            "WHERE ecosistema = ANY(:e) AND paquete = ANY(:p)"
        ), {"e": list(ecosistemas), "p": list(paquetes)}):
            avisos.setdefault((e, p), []).append((cve, corregida))
    return avisos


def _ubicar(maquina: Maquina) -> Sistema:
    """Qué sistema es y contra qué se compara. Sin datos, queda el motivo."""
    sistema, version = _limpio(maquina.sistema), (maquina.version or "").strip()
    res = Sistema(nombre=f"{NOMBRES.get(sistema, maquina.sistema or tr('Sistema sin dato'))} {version}".strip())
    if sistema.startswith("windows"):
        res.familia = "windows"
        m = _REVISION.fullmatch((maquina.compilacion or "").strip())
        if m:
            producto = "windows server" if sistema == "windows server" else "windows"
            res.ecosistemas = (producto, int(m[1]), int(m[2]))
        else:
            res.motivos.append(tr("El inventario no trae el número de revisión de Windows"))
        return res
    res.familia = "linux"
    mayor = version[:5] if sistema == "ubuntu" else version.split(".")[0]
    if mayor not in _DISTROS.get(sistema, ()):
        res.motivos.append(tr("No hay avisos cargados para {nombre}", nombre=res.nombre))
    elif not maquina.paquetes:
        res.motivos.append(tr("El inventario no trae los paquetes del sistema"))
    else:
        res.ecosistemas = ((f"rhel:{version}", f"rhel:{mayor}") if sistema == "rhel" and version != mayor
                           else (f"{sistema}:{mayor}",))
    return res


def evaluar_sistemas(central: Connection, maquinas: list[Maquina],
                     ahora: datetime | None = None) -> list[Sistema]:
    ahora = ahora or datetime.now(timezone.utc)
    pares = [(m, _ubicar(m)) for m in maquinas]
    fuentes = dict(central.execute(text("SELECT fuente_id, ultimo_exito FROM fuentes")).all())
    avisos = _cargar_avisos(central, pares)
    parches: dict = {}
    cache: dict = {}

    for maquina, res in pares:
        sistema = _limpio(maquina.sistema)
        if not res.ecosistemas:
            continue
        impedimentos = []
        if res.familia == "windows":
            fuente = "msrc"
            producto, compilacion, revision = res.ecosistemas
            if (producto, compilacion) not in parches:
                parches[producto, compilacion] = central.execute(text(
                    "SELECT cve_id, max(revision), max(publicada) FROM parches_windows "
                    "WHERE producto = :p AND compilacion = :c GROUP BY cve_id"
                ), {"p": producto, "c": compilacion}).all()
            filas = parches[producto, compilacion]
            res.evaluado = bool(filas)
            if not filas:
                res.motivos.append(tr("No hay parches cargados para la compilación {c}", c=compilacion))
                continue
            res.fallas = {
                cve: Hallazgo(cve, None, maquina.compilacion, f"10.0.{compilacion}.{fija}")
                for cve, fija, _ in filas if revision < fija}
            ultima: date | None = max((f[2] for f in filas if f[2]), default=None)
            if ultima and ahora.date() - ultima > ANTIGUEDAD_WINDOWS:
                impedimentos.append(tr("Microsoft no publica parches para esta compilación desde {ultima}", ultima=ultima))
        else:
            fuente = {"ubuntu": "ubuntu", "debian": "debian", "rhel": "redhat"}[sistema]
            res.evaluado = any(e in res.ecosistemas for e, _ in avisos)
            if not res.evaluado:
                res.motivos.append(tr("No hay avisos cargados para {nombre}", nombre=res.nombre))
                continue
            _evaluar_linux(res, maquina, sistema, avisos, cache)
            if sistema == "rhel":
                impedimentos.append(tr("Red Hat solo publica acá lo ya corregido: las fallas sin corrección no se conocen"))
            if tr("No se sabe qué kernel está en uso") in res.motivos:
                impedimentos.append("")

        t = fuentes.get(fuente)
        if t is None or ahora - t > VIGENCIA_FUENTE:
            impedimentos.append(tr("Fuente sin actualizar: {fuente}", fuente=fuente))
        if soporte(sistema, maquina.version, ahora.date())[0] == SIN_SOPORTE:
            impedimentos.append(tr("Sistema sin soporte: puede haber fallas sin publicar"))
        res.confiable = not impedimentos
        res.motivos += [i for i in impedimentos if i]

    cves = {c for _, r in pares for c in r.fallas}
    if cves:
        lista = {"c": list(cves)}
        kev = set(central.execute(text("SELECT cve_id FROM kev WHERE cve_id = ANY(:c)"), lista).scalars())
        epss = dict(central.execute(
            text("SELECT cve_id, probabilidad FROM epss WHERE cve_id = ANY(:c)"), lista).all())
        for _, res in pares:
            for cve, f in res.fallas.items():
                f.en_kev, f.epss = cve in kev, epss.get(cve)

    for _, res in pares:
        if res.fallas:
            res.estado = ALERTA if any(f.en_kev for f in res.fallas.values()) else DESACTUALIZADO
        elif res.evaluado and res.confiable:
            res.estado = SIN_FALLAS
    return [r for _, r in pares]


def filas_de_cve(central: Connection, cve: str) -> dict:
    """Qué dicen las tablas del sistema sobre un CVE: {familia: {claves con datos}}."""
    salida: dict = {}
    for e in central.execute(text(
            "SELECT DISTINCT ecosistema FROM avisos_paquetes WHERE cve_id = :c"), {"c": cve}).scalars():
        salida.setdefault("linux", set()).add(e)
    for producto, compilacion in central.execute(text(
            "SELECT DISTINCT producto, compilacion FROM parches_windows WHERE cve_id = :c"), {"c": cve}):
        salida.setdefault("windows", set()).add((producto, compilacion))
    return salida


def juzgar(res: Sistema, filas: dict, cve: str) -> str | None:
    """"afecta", "no_afecta", "no_lo_se" o None si el CVE no es de este tipo de sistema."""
    if cve in res.fallas:
        return "afecta"
    claves = filas.get(res.familia)
    if not claves:
        return None
    if not res.evaluado or not res.confiable or not res.ecosistemas:
        return NO_SE
    if res.familia == "windows":
        return "no_afecta" if res.ecosistemas[:2] in claves else NO_SE
    return "no_afecta" if claves & set(res.ecosistemas) else NO_SE
