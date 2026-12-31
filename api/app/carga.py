"""Carga de equipos desde un CSV (muchos) o un JSON (uno).

El archivo no es confiable. Un equipo con algún error no se carga: una lista de
programas a medias podría verse verde. Un dato vacío o desconocido no es error.
"""
import csv
import io
import json
from collections import Counter
from dataclasses import dataclass, field
from datetime import date, timedelta

from sqlalchemy import Connection, text

from app import versiones
from app.catalogo import reconocer
from app.soporte import NO_SE, soporte

MAX_BYTES = 5 * 1024 * 1024
MAX_FILAS = 20_000

_EQUIPO = ("identificador", "equipo", "grupo", "sistema", "version_sistema", "fecha_inventario")
_PROGRAMA = ("programa", "version", "origen")
_LARGOS = {"identificador": 128, "equipo": 128, "grupo": 128, "sistema": 50,
           "version_sistema": 50, "fecha_inventario": 10, "programa": 200, "version": 100,
           "origen": 30}
_OBLIGATORIOS = ("identificador", "equipo", "grupo")


class ArchivoInvalido(ValueError):
    """No se puede cargar nada del archivo."""


@dataclass
class Equipo:
    datos: dict
    programas: dict = field(default_factory=dict)   # (programa, version, origen) sin repetir


@dataclass
class Lectura:
    equipos: list[Equipo]
    errores: list[dict]
    rechazados: list[str]      # identificadores, o nombres si no se sabe cuál es


def _error_campo(nombre: str, valor) -> str | None:
    if not isinstance(valor, str):
        return f"'{nombre}' tiene que ser texto"
    if len(valor) > _LARGOS[nombre]:
        return f"'{nombre}' supera los {_LARGOS[nombre]} caracteres"
    if valor and not valor.isprintable():
        return f"'{nombre}' tiene caracteres de control"
    if not valor and nombre in _OBLIGATORIOS:
        return f"Falta '{nombre}'"
    if valor and nombre == "fecha_inventario":
        try:
            fecha = date.fromisoformat(valor)
        except ValueError:
            return "La fecha no tiene el formato AAAA-MM-DD"
        if fecha > date.today() + timedelta(days=1):
            return "La fecha del inventario está en el futuro"
    return None


def _limpiar(fila: dict) -> dict:
    return {k: v.strip() if isinstance(v, str) else v for k, v in fila.items()}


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
            motivos.append("Hay versión u origen pero falta el nombre del programa")
        ident, nombre = fila["identificador"], fila["equipo"]
        if not motivos:
            datos = {n: fila[n] for n in _EQUIPO}
            equipo = equipos.setdefault(ident, Equipo(datos))
            if equipo.datos != datos:
                motivos.append("El mismo identificador aparece con datos de equipo distintos")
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
                f"La fila {numero} no dice de qué equipo es: no se cargó nada")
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
        raise ArchivoInvalido("El archivo no está en UTF-8") from None
    if "\0" in texto:
        raise ArchivoInvalido("El archivo no es de texto")
    return texto


def leer_csv(contenido: bytes) -> Lectura:
    lector = csv.reader(io.StringIO(_texto(contenido), newline=""), delimiter=";", strict=True)
    columnas = set(_EQUIPO + _PROGRAMA)
    try:
        encabezado = [c.strip().lower() for c in next(lector, [])]
        presentes = set(encabezado)
        if len(encabezado) != len(presentes) or \
                presentes not in (columnas, columnas - {"fecha_inventario"}):
            raise ArchivoInvalido("La primera fila tiene que ser: " +
                                  ";".join(_EQUIPO[:5] + _PROGRAMA + _EQUIPO[5:]))
        filas = []
        for valores in lector:
            if not valores:
                continue
            if len(valores) != len(encabezado):
                # No se puede saber a qué equipo le falta algo.
                raise ArchivoInvalido(
                    f"La línea {lector.line_num} tiene {len(valores)} columnas y van "
                    f"{len(encabezado)}: no se cargó nada")
            filas.append((lector.line_num,
                          {"fecha_inventario": ""} | dict(zip(encabezado, valores))))
            if len(filas) > MAX_FILAS:
                raise ArchivoInvalido(f"El archivo supera las {MAX_FILAS} filas")
    except csv.Error:
        raise ArchivoInvalido(f"El CSV está mal formado cerca de la línea {lector.line_num}") \
            from None
    if not filas:
        raise ArchivoInvalido("El archivo no tiene equipos")
    return _agrupar(filas)


def leer_json(contenido: bytes) -> Lectura:
    try:
        datos = json.loads(_texto(contenido))
    except (json.JSONDecodeError, RecursionError):
        raise ArchivoInvalido("El JSON está mal formado") from None
    claves = set(_EQUIPO) | {"programas"}
    if not isinstance(datos, dict) or not claves - {"fecha_inventario"} <= set(datos) <= claves:
        raise ArchivoInvalido("El JSON tiene que ser un equipo con: " + ", ".join(
            _EQUIPO + ("programas",)))
    programas = datos["programas"]
    if not isinstance(programas, list) or len(programas) > MAX_FILAS:
        raise ArchivoInvalido(f"'programas' tiene que ser una lista de hasta {MAX_FILAS}")
    equipo = {n: datos.get(n) if datos.get(n) is not None else "" for n in _EQUIPO}
    filas = []
    for numero, p in enumerate(programas, 1):
        if not isinstance(p, dict) or not set(p) <= set(_PROGRAMA) or not p.get("programa"):
            raise ArchivoInvalido(
                f"El programa {numero} tiene que tener 'programa' y, si hay, 'version' y 'origen'")
        filas.append((numero, equipo | {n: p.get(n) if p.get(n) is not None else ""
                                        for n in _PROGRAMA}))
    return _agrupar(filas or [(1, equipo | dict.fromkeys(_PROGRAMA, ""))])


def guardar(usuarios: Connection, empresa_id, lectura: Lectura) -> dict:
    """Crea o actualiza. La lista de programas de cada equipo se reemplaza entera.

    `usuarios` tiene que venir en una transacción con la empresa ya fijada.
    """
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
            " version_sistema, fecha_inventario) VALUES (:e, :g, :i, :n, :s, :v, :f) "
            "ON CONFLICT (empresa_id, identificador) DO UPDATE SET grupo_id = excluded.grupo_id,"
            " nombre = excluded.nombre, sistema = excluded.sistema,"
            " version_sistema = excluded.version_sistema,"
            " fecha_inventario = excluded.fecha_inventario "
            "RETURNING equipo_id, (xmax = 0) AS nuevo"
        ), {"e": empresa_id, "g": grupos[d["grupo"]], "i": d["identificador"], "n": d["equipo"],
            "s": d["sistema"] or None, "v": d["version_sistema"] or None,
            "f": d["fecha_inventario"] or None}).one()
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
        yield f"{d['sistema']} {d['version_sistema']}".strip() or "(vacío)", \
            "No se reconoce el sistema o su versión"
    if not equipo.programas:
        yield "(sin programas)", "El equipo no trae programas"
    for programa, version, origen in equipo.programas:
        dicho = f"{programa} {version}".strip()
        if reconocer(programa) is None:
            yield dicho, "Programa no reconocido"
        elif not version:
            yield programa, "Falta la versión"
        elif versiones.numerica(version.removesuffix("esr")) is None \
                and versiones.partes_dpkg(version) is None:
            yield dicho, "No se puede leer la versión"
        elif sistema in ("ubuntu", "debian") and not origen:
            yield dicho, "Falta cómo se instaló (distribución o fabricante)"


def revisar(usuarios: Connection, lectura: Lectura, maximo: int = 500) -> dict:
    """Qué pasaría al guardar. No escribe nada."""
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
