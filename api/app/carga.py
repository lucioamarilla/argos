"""Carga de equipos desde un CSV (muchos) o un JSON (uno).

El archivo no es confiable. Un equipo con algún error no se carga: una lista de
programas a medias podría verse verde. Un dato vacío o desconocido no es error.
"""
import csv
import io
import json
import re
from collections import Counter
from dataclasses import dataclass, field
from datetime import date, timedelta

from sqlalchemy import Connection, text

from app import versiones
from app.catalogo import reconocer
from app.soporte import NO_SE, soporte
from app.idioma import tr

MAX_BYTES = 5 * 1024 * 1024
MAX_FILAS = 20_000
# Topes por empresa. Sin ellos un archivo puede dejar la API sin responder para todos:
# cada versión distinta se evalúa contra miles de fallas.
MAX_EQUIPOS = 2_000
MAX_VERSIONES = 100            # distintas de un mismo programa o paquete

_EQUIPO = ("identificador", "equipo", "grupo", "sistema", "version_sistema", "fecha_inventario",
           "compilacion", "kernel", "kernel_paquete")
# Pueden faltar. Los dos últimos, y paquetes y avisos, solo los trae el JSON del script.
_OPCIONALES = ("fecha_inventario", "compilacion", "kernel", "kernel_paquete")
_SOLO_JSON = ("kernel", "kernel_paquete", "paquetes", "avisos")
_PAQUETE = re.compile(r"[A-Za-z0-9][A-Za-z0-9+._-]{0,199}")
_PROGRAMA = ("programa", "version", "origen")
_LARGOS = {"identificador": 128, "equipo": 128, "grupo": 128, "sistema": 50,
           "version_sistema": 50, "fecha_inventario": 10, "programa": 200, "version": 100,
           "origen": 30, "compilacion": 40, "kernel": 100, "kernel_paquete": 100}
_OBLIGATORIOS = ("identificador", "equipo", "grupo")


class ArchivoInvalido(ValueError):
    """No se puede cargar nada del archivo."""


@dataclass
class Equipo:
    datos: dict
    programas: dict = field(default_factory=dict)   # (programa, version, origen) sin repetir
    paquetes: dict = field(default_factory=dict)    # (paquete de la distribución, version)
    avisos: list = field(default_factory=list)      # lo que el script no pudo leer


@dataclass
class Lectura:
    equipos: list[Equipo]
    errores: list[dict]
    rechazados: list[str]      # identificadores, o nombres si no se sabe cuál es


def _error_campo(nombre: str, valor) -> str | None:
    if not isinstance(valor, str):
        return tr("'{nombre}' tiene que ser texto", nombre=nombre)
    if len(valor) > _LARGOS[nombre]:
        return tr("'{nombre}' supera los {n} caracteres", nombre=nombre, n=_LARGOS[nombre])
    if valor and not valor.isprintable():
        return tr("'{nombre}' tiene caracteres de control", nombre=nombre)
    if not valor and nombre in _OBLIGATORIOS:
        return tr("Falta '{nombre}'", nombre=nombre)
    if valor and nombre == "fecha_inventario":
        try:
            fecha = date.fromisoformat(valor)
        except ValueError:
            return tr("La fecha no tiene el formato AAAA-MM-DD")
        if fecha > date.today() + timedelta(days=1):
            return tr("La fecha del inventario está en el futuro")
    return None


_SUELTOS = re.compile("[\ud800-\udfff]")


def _limpiar(fila: dict) -> dict:
    # Un par suelto de UTF-16 no se puede devolver en una respuesta: pasa a ser un control,
    # que se rechaza como tal.
    return {k: _SUELTOS.sub("\x01", v).strip() if isinstance(v, str) else v
            for k, v in fila.items()}


def _agrupar(filas: list[tuple[int, dict]]) -> Lectura:
    """filas: (número, campos) con todas las columnas."""
    equipos: dict[str, Equipo] = {}
    errores: list[dict] = []
    malos: set[str] = set()
    sin_id: set[str] = set()     # nombres de equipos con alguna fila sin identificador
    for numero, fila in filas:
        fila = _limpiar(fila)
        motivos = [m for n in _EQUIPO + _PROGRAMA if (m := _error_campo(n, fila[n]))]
        if not motivos and not fila["programa"] and (fila["version"] or fila["origen"]):
            motivos.append(tr("Hay versión u origen pero falta el nombre del programa"))
        ident, nombre = fila["identificador"], fila["equipo"]
        if not motivos:
            datos = {n: fila[n] for n in _EQUIPO}
            equipo = equipos.setdefault(ident, Equipo(datos))
            if equipo.datos != datos:
                motivos.append(tr("El mismo identificador aparece con datos de equipo distintos"))
            elif fila["programa"]:
                equipo.programas[tuple(fila[n] for n in _PROGRAMA)] = None
        if not motivos:
            continue
        errores.append({"fila": numero, "identificador": ident, "motivo": "; ".join(motivos)})
        if isinstance(ident, str) and ident:
            malos.add(ident)
        elif isinstance(nombre, str) and nombre:
            sin_id.add(nombre)
        else:
            raise ArchivoInvalido(
                tr("La fila {n} no dice de qué equipo es: no se cargó nada", n=numero))
    malos |= {i for i, e in equipos.items() if e.datos["equipo"] in sin_id}
    nombres_cubiertos = {e.datos["equipo"] for i, e in equipos.items() if i in malos}
    return Lectura(
        [e for i, e in equipos.items() if i not in malos],
        errores,
        sorted(malos) + sorted(sin_id - nombres_cubiertos),
    )


def _texto(contenido: bytes) -> str:
    try:
        texto = contenido.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise ArchivoInvalido(tr("El archivo no está en UTF-8")) from None
    if "\0" in texto:
        raise ArchivoInvalido(tr("El archivo no es de texto"))
    return texto


def leer_csv(contenido: bytes) -> Lectura:
    lector = csv.reader(io.StringIO(_texto(contenido), newline=""), delimiter=";", strict=True)
    columnas = set(_EQUIPO + _PROGRAMA) - set(_SOLO_JSON)
    try:
        encabezado = [c.strip().lower() for c in next(lector, [])]
        presentes = set(encabezado)
        if len(encabezado) != len(presentes) or \
                not columnas - {"fecha_inventario", "compilacion"} <= presentes <= columnas:
            raise ArchivoInvalido(
                tr("La primera fila tiene que ser: {columnas} y, si se quiere, fecha_inventario y compilacion", columnas=";".join(_EQUIPO[:5] + _PROGRAMA)))
        filas = []
        for valores in lector:
            if not valores:
                continue
            if len(valores) != len(encabezado):
                # No se puede saber a qué equipo le falta algo.
                raise ArchivoInvalido(
                    tr("La línea {linea} tiene {hay} columnas y van {van}: no se cargó nada", linea=lector.line_num, hay=len(valores), van=len(encabezado)))
            filas.append((lector.line_num,
                          dict.fromkeys(_OPCIONALES, "") | dict(zip(encabezado, valores))))
            if len(filas) > MAX_FILAS:
                raise ArchivoInvalido(tr("El archivo supera las {n} filas", n=MAX_FILAS))
    except csv.Error:
        raise ArchivoInvalido(tr("El CSV está mal formado cerca de la línea {linea}", linea=lector.line_num)) \
            from None
    if not filas:
        raise ArchivoInvalido(tr("El archivo no tiene equipos"))
    return _agrupar(filas)


def leer_json(contenido: bytes) -> Lectura:
    try:
        datos = json.loads(_texto(contenido))
    except (ValueError, RecursionError):   # incluye números de miles de cifras
        raise ArchivoInvalido(tr("El JSON está mal formado")) from None
    claves = set(_EQUIPO) | {"programas", "paquetes", "avisos"}
    obligatorias = set(_EQUIPO[:5]) | {"programas"}
    if not isinstance(datos, dict) or not obligatorias <= set(datos) <= claves:
        raise ArchivoInvalido(tr("El JSON tiene que ser un equipo con: {campos}", campos=", ".join(_EQUIPO[:5] + ("programas",))))
    programas = datos["programas"]
    if not isinstance(programas, list) or len(programas) > MAX_FILAS:
        raise ArchivoInvalido(tr("'programas' tiene que ser una lista de hasta {n}", n=MAX_FILAS))
    equipo = {n: datos.get(n) if datos.get(n) is not None else "" for n in _EQUIPO}
    filas = []
    for numero, p in enumerate(programas, 1):
        if not isinstance(p, dict) or not set(p) <= set(_PROGRAMA) or not p.get("programa"):
            raise ArchivoInvalido(
                tr("El programa {n} tiene que tener 'programa' y, si hay, 'version' y 'origen'", n=numero))
        filas.append((numero, equipo | {n: p.get(n) if p.get(n) is not None else ""
                                        for n in _PROGRAMA}))
    lectura = _agrupar(filas or [(1, equipo | dict.fromkeys(_PROGRAMA, ""))])
    paquetes, avisos = datos.get("paquetes") or [], datos.get("avisos") or []
    if not isinstance(paquetes, list) or len(paquetes) > MAX_FILAS or not all(
            isinstance(p, list) and len(p) == 2 and all(isinstance(x, str) for x in p)
            and _PAQUETE.fullmatch(p[0]) and 0 < len(p[1]) <= 100 and p[1].isprintable()
            for p in paquetes):
        raise ArchivoInvalido(tr("'paquetes' tiene que ser una lista de hasta {n} pares [paquete, versión]", n=MAX_FILAS))
    if not isinstance(avisos, list) or len(avisos) > 50 or not all(
            isinstance(a, str) and len(a) <= 200 and a.isprintable() for a in avisos):
        raise ArchivoInvalido(tr("'avisos' tiene que ser una lista corta de textos"))
    for e in lectura.equipos:
        e.paquetes = dict.fromkeys(map(tuple, paquetes))
        e.avisos = list(avisos)
    return lectura


def controlar_topes(usuarios: Connection, lectura: Lectura) -> None:
    """Levanta si, sumado a lo que ya hay, se pasa algún tope. No se recorta nada."""
    ids = [e.datos["identificador"] for e in lectura.equipos]
    otros = usuarios.execute(text(
        "SELECT count(*) FROM equipos WHERE NOT identificador = ANY(:i)"), {"i": ids}).scalar_one()
    if otros + len(ids) > MAX_EQUIPOS:
        raise ArchivoInvalido(tr("Se pasaría de {n} equipos por empresa: no se cargó nada", n=MAX_EQUIPOS))

    versiones_de: dict = {}

    def sumar(clave, nombre, version):
        vistas = versiones_de.setdefault(clave, set())
        vistas.add(version)
        if len(vistas) > MAX_VERSIONES:
            raise ArchivoInvalido(
                tr("Hay más de {n} versiones distintas de '{nombre}': no se cargó nada", n=MAX_VERSIONES, nombre=nombre[:60]))

    nuevos = [(n, v) for e in lectura.equipos for n, v, _ in e.programas]
    paquetes = [par for e in lectura.equipos for par in e.paquetes]
    for sql, pares in (
        ("SELECT DISTINCT nombre_original, version FROM programas_instalados p "
         "JOIN equipos e USING (empresa_id, equipo_id) WHERE NOT identificador = ANY(:i)", nuevos),
        ("SELECT DISTINCT paquete, p.version FROM paquetes_instalados p "
         "JOIN equipos e USING (empresa_id, equipo_id) WHERE NOT identificador = ANY(:i)", paquetes),
    ):
        es_programa = pares is nuevos
        for nombre, version in [*usuarios.execute(text(sql), {"i": ids}), *pares]:
            if not es_programa:
                sumar(("paquete", nombre), nombre, version)
            elif que := reconocer(nombre):    # lo que no se reconoce no se evalúa
                sumar(("programa", que.producto), nombre, version or "")


def guardar(usuarios: Connection, empresa_id, lectura: Lectura) -> dict:
    """Crea o actualiza. La lista de programas de cada equipo se reemplaza entera.

    `usuarios` tiene que venir en una transacción con la empresa ya fijada.
    """
    controlar_topes(usuarios, lectura)
    grupos: dict[str, object] = {}
    creados = actualizados = 0
    no_reconocidos: Counter = Counter()
    # Siempre en el mismo orden, para que dos cargas a la vez no se traben.
    for equipo in sorted(lectura.equipos, key=lambda e: e.datos["identificador"]):
        d = equipo.datos
        if d["grupo"] not in grupos:
            usuarios.execute(text(
                "INSERT INTO grupos (empresa_id, nombre) VALUES (:e, :n) ON CONFLICT DO NOTHING"
            ), {"e": empresa_id, "n": d["grupo"]})
            grupos[d["grupo"]] = usuarios.execute(text(
                "SELECT grupo_id FROM grupos WHERE nombre = :n"), {"n": d["grupo"]}).scalar_one()
        equipo_id, nuevo = usuarios.execute(text(
            "INSERT INTO equipos (empresa_id, grupo_id, identificador, nombre, sistema,"
            " version_sistema, fecha_inventario, compilacion, kernel, kernel_paquete, avisos,"
            " visto) VALUES (:e, :g, :i, :n, :s, :v, :f, :c, :k, :kp, :a, now()) "
            "ON CONFLICT (empresa_id, identificador) DO UPDATE SET grupo_id = excluded.grupo_id,"
            " nombre = CASE WHEN equipos.renombrado THEN equipos.nombre ELSE excluded.nombre END,"
            " sistema = excluded.sistema,"
            " version_sistema = excluded.version_sistema,"
            " fecha_inventario = excluded.fecha_inventario,"
            " compilacion = excluded.compilacion, kernel = excluded.kernel,"
            " kernel_paquete = excluded.kernel_paquete, avisos = excluded.avisos,"
            " visto = excluded.visto "
            "RETURNING equipo_id, (xmax = 0) AS nuevo"
        ), {"e": empresa_id, "g": grupos[d["grupo"]], "i": d["identificador"], "n": d["equipo"],
            "s": d["sistema"] or None, "v": d["version_sistema"] or None,
            "f": d["fecha_inventario"] or None, "c": d["compilacion"] or None,
            "k": d["kernel"] or None, "kp": d["kernel_paquete"] or None,
            "a": equipo.avisos}).one()
        creados += nuevo
        actualizados += not nuevo
        usuarios.execute(text("DELETE FROM programas_instalados WHERE equipo_id = :q"),
                         {"q": equipo_id})
        if equipo.programas:
            usuarios.execute(text(
                "INSERT INTO programas_instalados"
                " (empresa_id, equipo_id, nombre_original, version, origen)"
                " VALUES (:e, :q, :n, :v, :o)"
            ), [{"e": empresa_id, "q": equipo_id, "n": n, "v": v or None, "o": o.lower() or None}
                for n, v, o in equipo.programas])
        usuarios.execute(text("DELETE FROM paquetes_instalados WHERE equipo_id = :q"),
                         {"q": equipo_id})
        if equipo.paquetes:
            usuarios.execute(text(
                "INSERT INTO paquetes_instalados (empresa_id, equipo_id, paquete, version) "
                "VALUES (:e, :q, :n, :v)"
            ), [{"e": empresa_id, "q": equipo_id, "n": n, "v": v} for n, v in equipo.paquetes])
        no_reconocidos.update(n for n, _, _ in equipo.programas if reconocer(n) is None)
    return {
        "equipos_creados": creados,
        "equipos_actualizados": actualizados,
        "equipos_rechazados": lectura.rechazados,
        "errores": lectura.errores,
        "no_reconocidos": [{"nombre": n, "instalaciones": c}
                           for n, c in no_reconocidos.most_common()],
    }


def _avisos(equipo: Equipo):
    """Lo que se va a guardar pero va a quedar en "no lo sé". (lo que decía, problema)."""
    d = equipo.datos
    sistema = d["sistema"].lower()
    if soporte(sistema, d["version_sistema"])[0] == NO_SE:
        yield f"{d['sistema']} {d['version_sistema']}".strip() or tr("(vacío)"), \
            tr("No se reconoce el sistema o su versión")
    if not equipo.programas and not equipo.paquetes:
        yield tr("(sin programas)"), tr("El equipo no trae programas")
    for aviso in equipo.avisos:
        yield tr("(aviso del script)"), aviso
    for programa, version, origen in equipo.programas:
        dicho = f"{programa} {version}".strip()
        if reconocer(programa) is None:
            yield dicho, tr("Programa no reconocido")
        elif not version:
            yield programa, tr("Falta la versión")
        elif versiones.numerica(version.removesuffix("esr")) is None \
                and versiones.partes_dpkg(version) is None:
            yield dicho, tr("No se puede leer la versión")
        elif sistema in ("ubuntu", "debian") and not origen:
            yield dicho, tr("Falta cómo se instaló (distribución o fabricante)")


def revisar(usuarios: Connection, lectura: Lectura, maximo: int = 500) -> dict:
    """Qué pasaría al guardar. No escribe nada."""
    controlar_topes(usuarios, lectura)
    existentes = set(usuarios.execute(text("SELECT identificador FROM equipos")).scalars())
    avisos = [{"equipo": e.datos["equipo"], "dicho": dicho, "problema": problema}
              for e in lectura.equipos for dicho, problema in _avisos(e)]
    nuevos = sum(e.datos["identificador"] not in existentes for e in lectura.equipos)
    return {
        "equipos": len(lectura.equipos),
        "equipos_nuevos": nuevos,
        "equipos_actualizados": len(lectura.equipos) - nuevos,
        "grupos": sorted({e.datos["grupo"] for e in lectura.equipos}),
        "programas_reconocidos": sum(
            reconocer(n) is not None for e in lectura.equipos for n, _, _ in e.programas),
        "avisos": avisos[:maximo],
        "avisos_total": len(avisos),
        "errores": lectura.errores[:maximo],
        "equipos_rechazados": lectura.rechazados,
    }
