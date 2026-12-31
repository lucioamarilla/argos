"""Estado de programas, PC y grupos, y qué PC afecta un CVE.

Las conexiones a `argos_usuarios` tienen que venir con la empresa ya fijada:
RLS filtra, así que lo de otra empresa directamente no existe.
"""
from collections import Counter
from dataclasses import asdict
from datetime import datetime, timezone
from functools import cmp_to_key

from sqlalchemy import Connection, text

from app import evaluacion, versiones
from app.busqueda import cargar_datos
from app.catalogo import PRODUCTOS, reconocer
from app.evaluacion import NO_SE, Datos, Programa, evaluar, juzgar_cve, peor
from app.soporte import SIN_SOPORTE, soporte

ESTADOS = (evaluacion.ALERTA, evaluacion.DESACTUALIZADO, NO_SE, evaluacion.SIN_FALLAS)
AVISO_SISTEMA = "Los parches del sistema operativo no se evalúan en esta versión"

_EQUIPOS = ("SELECT equipo_id, grupo_id, identificador, nombre, sistema, version_sistema,"
            " fecha_inventario FROM equipos")
_PROGRAMAS = ("SELECT programa_id, p.equipo_id, nombre_original, version, origen,"
              " sistema, version_sistema FROM programas_instalados p"
              " JOIN equipos e USING (empresa_id, equipo_id)")


def _programa(fila) -> Programa:
    sistema = " ".join((fila.sistema or "").lower().split())
    if sistema in ("windows 10", "windows 11"):
        sistema = "windows"
    return Programa(fila.nombre_original, fila.version, fila.origen, sistema,
                    fila.version_sistema)


def _evaluar_lote(central: Connection, filas) -> tuple[Datos, dict]:
    """Lee la base central una vez y evalúa cada combinación distinta una sola vez."""
    programas = {_programa(f) for f in filas}
    productos = {que.producto for p in programas if (que := reconocer(p.nombre))}
    # Las reglas de Chrome hacen falta para juzgar un CVE en Edge.
    datos = cargar_datos(central, productos | ({"chrome"} if "edge" in productos else set()))
    return datos, {p: evaluar(p, datos) for p in programas}


def cobertura(central: Connection) -> list[dict]:
    return [dict(f) for f in central.execute(text(
        "SELECT fuente_id, nombre, ultimo_exito, cobertura_desde FROM fuentes ORDER BY fuente_id"
    )).mappings()]


def _actualizar_a(fallas) -> str | None:
    """La versión más alta entre las que corrigen: con esa se cubren las que tienen arreglo."""
    topes = [f for f in fallas if f.corrige]
    if not topes:
        return None
    if topes[0].fuente in ("debian", "ubuntu"):
        return max((f.corrige for f in topes),
                   key=cmp_to_key(lambda a, b: versiones.comparar_dpkg(a, b) or 0))
    return max((f.corrige for f in topes), key=lambda v: versiones.numerica(v) or ())


def _ficha_programa(fila, resultado, maximo: int | None = None) -> dict:
    """`maximo`: cuántas fallas listar (las de KEV y mayor EPSS van primero)."""
    ficha = asdict(resultado)
    ficha.update(programa_id=fila.programa_id, equipo_id=fila.equipo_id,
                 nombre=fila.nombre_original, origen=fila.origen,
                 producto_nombre=PRODUCTOS.get(resultado.producto),
                 actualizar_a=_actualizar_a(resultado.fallas),
                 sin_correccion=sum(not f.corrige for f in resultado.fallas),
                 fallas_total=len(resultado.fallas),
                 kev_total=sum(f.en_kev for f in resultado.fallas),
                 inciertas_total=len(resultado.inciertas))
    if maximo is not None:
        ficha["fallas"] = ficha["fallas"][:maximo]
        ficha["inciertas"] = ficha["inciertas"][:maximo]
    return ficha


def _ficha_equipo(equipo, propios: list) -> dict:
    """`propios`: pares (fila, resultado) de ese equipo. Sin programas es "no lo sé"."""
    estado_so, explicacion = soporte(equipo.sistema, equipo.version_sistema)
    por_producto: dict[str, set] = {}
    for _, r in propios:
        por_producto.setdefault(r.producto or "otro", set()).add(r.estado)
    return {
        "equipo_id": equipo.equipo_id, "grupo_id": equipo.grupo_id,
        "identificador": equipo.identificador, "nombre": equipo.nombre,
        "fecha_inventario": equipo.fecha_inventario,
        "estado": peor(r.estado for _, r in propios),
        "programas": {p: peor(e) for p, e in por_producto.items()},
        "sistema": {"nombre": equipo.sistema, "version": equipo.version_sistema,
                    "soporte": estado_so, "explicacion": explicacion, "aviso": AVISO_SISTEMA},
    }


def estado_programa(central: Connection, usuarios: Connection, programa_id) -> dict | None:
    fila = usuarios.execute(
        text(_PROGRAMAS + " WHERE programa_id = :id"), {"id": programa_id}).first()
    if fila is None:
        return None
    _, resultados = _evaluar_lote(central, [fila])
    return _ficha_programa(fila, resultados[_programa(fila)]) | {"cobertura": cobertura(central)}


def estado_equipo(central: Connection, usuarios: Connection, equipo_id) -> dict | None:
    equipo = usuarios.execute(
        text(_EQUIPOS + " WHERE equipo_id = :id"), {"id": equipo_id}).first()
    if equipo is None:
        return None
    filas = usuarios.execute(
        text(_PROGRAMAS + " WHERE p.equipo_id = :id ORDER BY nombre_original"),
        {"id": equipo_id}).all()
    _, resultados = _evaluar_lote(central, filas)
    propios = [(f, resultados[_programa(f)]) for f in filas]
    propios.sort(key=lambda par: ESTADOS.index(par[1].estado))
    ficha = _ficha_equipo(equipo, propios)
    ficha["programas"] = [_ficha_programa(f, r, maximo=20) for f, r in propios]
    ficha["grupo"] = usuarios.execute(
        text("SELECT nombre FROM grupos WHERE grupo_id = :id"), {"id": equipo.grupo_id}).scalar()
    ficha["cobertura"] = cobertura(central)
    return ficha


def _resumir(equipos, filas, resultados, grupos: dict) -> dict:
    """Totales, fichas y qué actualizar para un conjunto de equipos ya evaluado."""
    por_equipo: dict = {}
    fallas: dict = {}          # cve -> (falla, equipos afectados)
    acciones: dict = {}        # producto -> (estados, equipos)
    no_reconocidos: Counter = Counter()
    for fila in filas:
        r = resultados[_programa(fila)]
        por_equipo.setdefault(fila.equipo_id, []).append((fila, r))
        if r.producto is None:
            no_reconocidos[fila.nombre_original] += 1
        if r.fallas:
            estados, afectados = acciones.setdefault(r.producto, (set(), set()))
            estados.add(r.estado)
            afectados.add(fila.equipo_id)
        for f in r.fallas:
            fallas.setdefault(f.cve, (f, set()))[1].add(fila.equipo_id)

    fichas = [_ficha_equipo(e, por_equipo.get(e.equipo_id, [])) for e in equipos]
    fichas.sort(key=lambda f: ESTADOS.index(f["estado"]))
    urgentes = sorted(fallas.values(), key=lambda par: (
        not par[0].en_kev, -len(par[1]), -(par[0].epss or 0), par[0].cve))
    cuenta = Counter(f["estado"] for f in fichas)
    lista = [{
        "producto": producto, "nombre": PRODUCTOS[producto], "estado": peor(estados),
        "equipos": [{"equipo_id": f["equipo_id"], "nombre": f["nombre"]}
                    for f in sorted(fichas, key=lambda f: f["nombre"])
                    if f["equipo_id"] in afectados],
        "grupos": sorted({grupos[f["grupo_id"]] for f in fichas if f["equipo_id"] in afectados}),
    } for producto, (estados, afectados) in acciones.items()]
    lista.sort(key=lambda a: (ESTADOS.index(a["estado"]), -len(a["equipos"]), a["nombre"]))
    return {
        "estado": peor(f["estado"] for f in fichas),
        "equipos_total": len(fichas),
        "por_estado": {e: cuenta[e] for e in ESTADOS},
        "sin_soporte": sum(f["sistema"]["soporte"] == SIN_SOPORTE for f in fichas),
        "acciones": lista,
        "urgentes": [{"cve": f.cve, "en_kev": f.en_kev, "epss": f.epss, "equipos": len(q)}
                     for f, q in urgentes[:10]],
        "no_reconocidos": [{"nombre": n, "instalaciones": c}
                           for n, c in no_reconocidos.most_common()],
        "equipos": fichas,
    }


def resumen_grupo(central: Connection, usuarios: Connection, grupo_id) -> dict | None:
    grupo = usuarios.execute(
        text("SELECT grupo_id, nombre FROM grupos WHERE grupo_id = :id"),
        {"id": grupo_id}).first()
    if grupo is None:
        return None
    equipos = usuarios.execute(
        text(_EQUIPOS + " WHERE grupo_id = :id ORDER BY nombre, identificador"),
        {"id": grupo_id}).all()
    filas = usuarios.execute(
        text(_PROGRAMAS + " WHERE e.grupo_id = :id"), {"id": grupo_id}).all()
    _, resultados = _evaluar_lote(central, filas)
    return {"grupo_id": grupo.grupo_id, "nombre": grupo.nombre,
            **_resumir(equipos, filas, resultados, {grupo.grupo_id: grupo.nombre}),
            "cobertura": cobertura(central)}


def resumen_empresa(central: Connection, usuarios: Connection) -> dict:
    """Todos los equipos evaluados una sola vez, con el total de cada grupo."""
    grupos = dict(usuarios.execute(text("SELECT grupo_id, nombre FROM grupos ORDER BY nombre")).all())
    equipos = usuarios.execute(text(_EQUIPOS + " ORDER BY nombre, identificador")).all()
    filas = usuarios.execute(text(_PROGRAMAS)).all()
    _, resultados = _evaluar_lote(central, filas)
    total = _resumir(equipos, filas, resultados, grupos)
    fichas = total.pop("equipos")
    total["grupos"] = []
    for grupo_id, nombre in grupos.items():
        propias = [f for f in fichas if f["grupo_id"] == grupo_id]
        cuenta = Counter(f["estado"] for f in propias)
        total["grupos"].append({
            "grupo_id": grupo_id, "nombre": nombre, "equipos_total": len(propias),
            "por_estado": {e: cuenta[e] for e in ESTADOS}})
    return total | {"cobertura": cobertura(central)}


def estado_fuentes(central: Connection) -> list[dict]:
    ahora = datetime.now(timezone.utc)
    return [f | {"al_dia": bool(f["ultimo_exito"])
                 and ahora - f["ultimo_exito"] <= evaluacion.VIGENCIA_FUENTE}
            for f in cobertura(central)]


def impacto_cve(central: Connection, usuarios: Connection, cve: str) -> dict:
    """¿Este CVE nos afecta? "no_afecta" solo si se pudo descartar en todo lo cargado."""
    equipos = usuarios.execute(text(_EQUIPOS + " ORDER BY nombre, identificador")).all()
    filas = usuarios.execute(text(_PROGRAMAS)).all()
    productos_cve = set(central.execute(
        text("SELECT DISTINCT producto FROM reglas WHERE cve_id = :c"), {"c": cve}).scalars())
    respuesta = {"afecta": NO_SE, "productos": sorted(productos_cve),
                 "afectados": [], "sin_confirmar": [], "motivos": []}
    if not productos_cve:
        respuesta["motivos"].append("Argos no tiene reglas para saber qué versiones afecta")
        return respuesta
    if not equipos:
        respuesta["motivos"].append("No hay equipos cargados")
        return respuesta

    datos, resultados = _evaluar_lote(central, filas)
    por_equipo: dict = {}
    for fila in filas:
        programa = _programa(fila)
        juicio = juzgar_cve(programa, resultados[programa], datos, cve)
        por_equipo.setdefault(fila.equipo_id, []).append((juicio, fila))

    for equipo in equipos:
        propios = por_equipo.get(equipo.equipo_id, [])
        base = {"equipo_id": equipo.equipo_id, "nombre": equipo.nombre}
        afectan = [f for j, f in propios if j == "afecta"]
        dudosos = [f for j, f in propios if j == NO_SE]
        if afectan:
            respuesta["afectados"].append(base | {"programas": [
                {"nombre": f.nombre_original, "version": f.version} for f in afectan]})
        elif dudosos or not propios:
            respuesta["sin_confirmar"].append(base | {"programas": [
                {"nombre": f.nombre_original, "version": f.version} for f in dudosos]})

    if respuesta["afectados"]:
        respuesta["afecta"] = "si"
    elif not respuesta["sin_confirmar"]:
        respuesta["afecta"] = "no"
    if respuesta["sin_confirmar"]:
        respuesta["motivos"].append(
            f"{len(respuesta['sin_confirmar'])} equipos sin poder confirmar")
    return respuesta
