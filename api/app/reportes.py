"""Reportes en PDF.

`armar` junta los datos (los mismos cálculos que la pantalla), `a_html` los pone
en la plantilla y `a_pdf` los imprime. Los nombres vienen de archivos subidos:
Jinja los escapa y WeasyPrint no puede cargar nada que no sean las fuentes locales.
"""
import os
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from jinja2 import Environment, FileSystemLoader
from sqlalchemy import Connection, text
from weasyprint import HTML
from weasyprint.urls import URLFetcher

from app import consecuencias, consultas
from app.catalogo import PRODUCTOS
from app.evaluacion import ALERTA, DESACTUALIZADO, NO_SE, SIN_FALLAS
from app import idioma
from app.idioma import N_, tr

TIPOS = {
    "direccion": N_("Resumen para dirección"),
    "peligros": N_("Peligros priorizados"),
    "equipos": N_("Detalle por equipo"),
}
ESTADOS = {
    ALERTA: N_("Falla usada en ataques"), DESACTUALIZADO: N_("Desactualizado"),
    NO_SE: N_("No lo sé"), SIN_FALLAS: N_("Sin fallas conocidas"),
}
MAXIMO_SIN_KEV = 30     # además de todas las de CISA KEV

AQUI = Path(__file__).resolve().parent
FUENTES_LETRA = Path(os.environ.get("ARGOS_LETRAS", AQUI.parent / "letras"))
ZONA = ZoneInfo(os.environ.get("ARGOS_ZONA", "America/Argentina/Buenos_Aires"))


def _fecha(iso: str | None, hora: bool = False) -> str:
    if not iso:
        return tr("sin dato")
    if len(iso) == 10:
        return "/".join(reversed(iso.split("-")))
    local = datetime.fromisoformat(iso).astimezone(ZONA)
    return local.strftime("%d/%m/%Y %H:%M" if hora else "%d/%m/%Y")


_entorno = Environment(loader=FileSystemLoader(AQUI / "plantillas"), autoescape=True,
                       trim_blocks=True, lstrip_blocks=True)
_entorno.filters["fecha"] = _fecha
_entorno.globals.update(ESTADOS=ESTADOS, SIN_TIPO=consecuencias.SIN_TIPO, tr=tr, idioma=idioma.actual)


def _equipos(n: int) -> str:
    return tr("1 equipo") if n == 1 else tr("{n} equipos", n=n)


def _titular(total: int, por: dict) -> str:
    if not total:
        return tr("No hay equipos cargados: no se sabe cómo está.")
    for estado, frase in ((ALERTA, N_("{n} de {equipos} con fallas que ya se usan en ataques.")),
                          (DESACTUALIZADO, N_("{n} de {equipos} con programas desactualizados."))):
        if por[estado]:
            return tr(frase, n=por[estado], equipos=_equipos(total))
    if por[NO_SE]:
        frase = N_("No se sabe cómo está {n} de {equipos}.") if por[NO_SE] == 1 else N_("No se sabe cómo están {n} de {equipos}.")
        return tr(frase, n=por[NO_SE], equipos=_equipos(total))
    return tr("Sin fallas conocidas en los programas evaluados.")


def armar(central: Connection, usuarios: Connection, tipo: str, grupo_id,
          ahora: datetime) -> dict | None:
    """Todo lo que usa el reporte, listo para guardar como JSON. None si no existe el grupo."""
    empresa = usuarios.execute(text("SELECT nombre FROM empresas")).scalar_one()
    equipos, filas, resultados, grupos = consultas.evaluar_alcance(central, usuarios, grupo_id)
    if grupo_id is not None and grupo_id not in grupos:
        return None
    sistemas = consultas.sistemas_de(central, usuarios, equipos)
    resumen = consultas.resumen_de(equipos, filas, resultados, grupos, sistemas)

    programas: dict = {}          # equipo_id -> [(fila, resultado)]
    fallas: dict = {}             # cve -> {falla, productos, equipos}
    for fila in filas:
        r = resultados[consultas.programa_de(fila)]
        programas.setdefault(fila.equipo_id, []).append((fila, r))
        for f in r.fallas:
            x = fallas.setdefault(f.cve, {"falla": f, "productos": set(), "equipos": set()})
            x["productos"].add(PRODUCTOS[r.producto])
            x["equipos"].add(fila.equipo_id)
    for equipo_id, so in sistemas.items():
        for cve, f in so.fallas.items():
            x = fallas.setdefault(cve, {"falla": f, "productos": set(), "equipos": set()})
            x["productos"].add(so.nombre)
            x["equipos"].add(equipo_id)
    detalle = consultas.detalles(central, fallas)

    fichas = []
    for ficha in resumen["equipos"]:
        propios = programas.get(ficha["equipo_id"], [])
        lista = [{
            "nombre": fila.nombre_original, "version": fila.version, "estado": r.estado,
            "actualizar_a": consultas.actualizar_a(r.fallas), "fallas": len(r.fallas),
            "kev": sum(f.en_kev for f in r.fallas), "motivos": r.motivos,
        } for fila, r in propios]
        lista.sort(key=lambda p: (consultas.ESTADOS.index(p["estado"]), p["nombre"]))
        fecha = ficha["fecha_inventario"]
        fichas.append({
            "nombre": ficha["nombre"], "grupo": grupos[ficha["grupo_id"]],
            "estado": ficha["estado"], "sistema": ficha["sistema"],
            "inventario": fecha.isoformat() if fecha else None, "programas": lista,
            "avisos": ficha["avisos"],
        })
    fichas.sort(key=lambda f: (consultas.ESTADOS.index(f["estado"]), f["grupo"], f["nombre"]))

    orden = sorted(fallas, key=lambda c: (
        not fallas[c]["falla"].en_kev, -(fallas[c]["falla"].epss or 0),
        -(detalle[c]["gravedad"] or 0), c))
    en_kev = [c for c in orden if fallas[c]["falla"].en_kev]
    listadas = en_kev + orden[len(en_kev):][:MAXIMO_SIN_KEV]
    peligros = [{
        "cve": c, "productos": sorted(fallas[c]["productos"]),
        "en_kev": fallas[c]["falla"].en_kev, "ransomware": detalle[c]["ransomware"],
        "epss": fallas[c]["falla"].epss, "gravedad": detalle[c]["gravedad"],
        "equipos": len(fallas[c]["equipos"]),
        "podria": consecuencias.frases(detalle[c]["cwes"]) or [tr(consecuencias.SIN_TIPO)],
    } for c in listadas]

    # "Qué puede pasar": los tipos de las fallas usadas en ataques; si no hay, los de todas.
    base = en_kev or orden
    ransomware = [c for c in en_kev if detalle[c]["ransomware"]]
    con_ransomware = set().union(*(fallas[c]["equipos"] for c in ransomware)) if ransomware else set()
    por_estado = resumen["por_estado"]
    return {
        "tipo": tipo, "titulo": tr(TIPOS[tipo]), "empresa": empresa,
        "grupo": grupos.get(grupo_id), "creado": ahora.isoformat(),
        "titular": _titular(resumen["equipos_total"], por_estado),
        "equipos_total": resumen["equipos_total"], "por_estado": por_estado,
        "sin_soporte": resumen["sin_soporte"],
        "acciones": [{"nombre": a["nombre"], "estado": a["estado"],
                      "equipos": [e["nombre"] for e in a["equipos"]]}
                     for a in resumen["acciones"]],
        "consecuencias": {
            "de_kev": bool(en_kev),
            "frases": consecuencias.frases({w for c in base for w in detalle[c]["cwes"]}),
            "cves": len(base), "sin_tipo": sum(not detalle[c]["cwes"] for c in base),
            "ransomware_cves": len(ransomware), "ransomware_equipos": len(con_ransomware),
        },
        "sin_saber": [f for f in fichas if f["estado"] == NO_SE],
        "con_dudas": sum(f["estado"] != NO_SE and any(p["estado"] == NO_SE for p in f["programas"])
                         for f in fichas),
        "peligros": peligros if tipo == "peligros" else [],
        "peligros_total": len(fallas), "peligros_kev": len(en_kev),
        "equipos": fichas if tipo == "equipos" else [],
        "fuentes": [{"nombre": f["nombre"], "al_dia": f["al_dia"],
                     "ultimo_exito": f["ultimo_exito"].isoformat() if f["ultimo_exito"] else None,
                     "cobertura_desde": f["cobertura_desde"].isoformat()
                     if f["cobertura_desde"] else None}
                    for f in consultas.estado_fuentes(central)],
    }


def a_html(datos: dict) -> str:
    return _entorno.get_template("reporte.html").render(d=datos, letras=FUENTES_LETRA.as_uri())


class SoloLetras(URLFetcher):
    """Nada de red, ni archivos fuera de la carpeta de fuentes de letra."""

    def fetch(self, url, headers=None):
        if not url.startswith(FUENTES_LETRA.as_uri() + "/") or ".." in url or "%" in url:
            raise ValueError(f"Recurso no permitido en un reporte: {url[:80]}")
        return super().fetch(url, headers)


def a_pdf(html: str) -> bytes:
    return HTML(string=html, url_fetcher=SoloLetras(allowed_protocols=["file"])).write_pdf()
