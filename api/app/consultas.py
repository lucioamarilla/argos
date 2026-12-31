"""Estado de programas, PC y grupos, y qué PC afecta un CVE.

Las conexiones a `argos_usuarios` tienen que venir con la empresa ya fijada:
RLS filtra, así que lo de otra empresa directamente no existe.
"""
from collections import Counter
from dataclasses import asdict
from datetime import date, datetime, timedelta, timezone
from functools import cmp_to_key

from sqlalchemy import Connection, bindparam, text

from app import consecuencias, evaluacion, sistema, versiones
from app.busqueda import cargar_datos
from app.catalogo import PRODUCTOS, reconocer
from app.evaluacion import NO_SE, Datos, Programa, evaluar, juzgar_cve, peor
from app.soporte import SIN_SOPORTE, soporte
from app.idioma import tr

ESTADOS = (evaluacion.ALERTA, evaluacion.DESACTUALIZADO, NO_SE, evaluacion.SIN_FALLAS)

# Pasado este tiempo, lo que decía el inventario ya no alcanza para dar algo por bueno.
INVENTARIO_VIGENTE = timedelta(days=30)
_EQUIPOS = ("SELECT equipo_id, grupo_id, identificador, nombre, sistema, version_sistema,"
            " fecha_inventario, compilacion, kernel_paquete, avisos, visto FROM equipos")
_PROGRAMAS = ("SELECT programa_id, p.equipo_id, nombre_original, version, origen,"
              " sistema, version_sistema FROM programas_instalados p"
              " JOIN equipos e USING (empresa_id, equipo_id)")


def programa_de(fila) -> Programa:
    sistema = " ".join((fila.sistema or "").lower().split())
    if sistema in ("windows 10", "windows 11"):
        sistema = "windows"
    return Programa(fila.nombre_original, fila.version, fila.origen, sistema,
                    fila.version_sistema)


def _evaluar_lote(central: Connection, filas) -> tuple[Datos, dict]:
    """Lee la base central una vez y evalúa cada combinación distinta una sola vez."""
    programas = {programa_de(f) for f in filas}
    productos = {que.producto for p in programas if (que := reconocer(p.nombre))}
    # Las reglas de Chrome hacen falta para juzgar un CVE en Edge.
    datos = cargar_datos(central, productos | ({"chrome"} if "edge" in productos else set()))
    return datos, {p: evaluar(p, datos) for p in programas}


def cobertura(central: Connection) -> list[dict]:
    # De los nombres de fuentes, solo este está en español.
    return [dict(f) | {"nombre": _fuente(f["nombre"])} for f in central.execute(text(
        "SELECT fuente_id, nombre, ultimo_exito, cobertura_desde, ultimo_error, error_en "
        "FROM fuentes ORDER BY fuente_id"
    )).mappings()]


def _fuente(nombre: str) -> str:
    return tr("Avisos de Mozilla") if nombre == "Avisos de Mozilla" else nombre


def actualizar_a(fallas) -> str | None:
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
                 actualizar_a=actualizar_a(resultado.fallas),
                 sin_correccion=sum(not f.corrige for f in resultado.fallas),
                 fallas_total=len(resultado.fallas),
                 kev_total=sum(f.en_kev for f in resultado.fallas),
                 inciertas_total=len(resultado.inciertas))
    if maximo is not None:
        ficha["fallas"] = ficha["fallas"][:maximo]
        ficha["inciertas"] = ficha["inciertas"][:maximo]
    return ficha


def sistemas_de(central: Connection, usuarios: Connection, equipos) -> dict:
    """equipo_id -> parches del sistema."""
    paquetes: dict = {}
    for f in usuarios.execute(text(
        "SELECT equipo_id, paquete, version FROM paquetes_instalados "
        "WHERE equipo_id = ANY(:q) ORDER BY paquete, version"),
            {"q": [e.equipo_id for e in equipos]}):
        paquetes.setdefault(f.equipo_id, []).append((f.paquete, f.version))
    resultados = sistema.evaluar_sistemas(central, [sistema.Maquina(
        e.sistema or "", e.version_sistema or "", e.compilacion, e.kernel_paquete,
        tuple(paquetes.get(e.equipo_id, ()))) for e in equipos])
    for e, r in zip(equipos, resultados):
        r.con_paquetes = e.equipo_id in paquetes
    return {e.equipo_id: r for e, r in zip(equipos, resultados)}


def ficha_equipo(equipo, propios: list, so) -> dict:
    """`propios`: pares (fila, resultado) de ese equipo; `so`: sus parches del sistema."""
    estado_so, explicacion = soporte(equipo.sistema, equipo.version_sistema)
    por_producto: dict[str, set] = {}
    for _, r in propios:
        por_producto.setdefault(r.producto or "otro", set()).add(r.estado)
    estados = [r.estado for _, r in propios] + [so.estado]
    # Lo que el script no pudo leer, o un inventario sin programas, no puede quedar en verde.
    if equipo.avisos or (not propios and not so.con_paquetes):
        estados.append(NO_SE)
    visto = equipo.fecha_inventario or (equipo.visto.date() if equipo.visto else None)
    viejo = bool(visto) and date.today() - visto > INVENTARIO_VIGENTE
    if viejo:
        estados.append(NO_SE)
    return {
        "equipo_id": equipo.equipo_id, "grupo_id": equipo.grupo_id,
        "identificador": equipo.identificador, "nombre": equipo.nombre,
        "fecha_inventario": equipo.fecha_inventario, "visto": equipo.visto, "viejo": viejo,
        "avisos": list(equipo.avisos),
        "estado": peor(estados),
        "programas": {p: peor(e) for p, e in por_producto.items()},
        "sistema": {"nombre": equipo.sistema, "version": equipo.version_sistema,
                    "soporte": estado_so, "explicacion": explicacion,
                    "titulo": so.nombre, "estado": so.estado, "motivos": so.motivos,
                    "fallas_total": len(so.fallas),
                    "kev_total": sum(f.en_kev for f in so.fallas.values()),
                    "con_correccion": sum(f.actualizable for f in so.fallas.values()),
                    "con_pro": sum(f.requiere_pro for f in so.fallas.values()),
                    "reiniciar": so.reiniciar},
    }


def estado_programa(central: Connection, usuarios: Connection, programa_id) -> dict | None:
    fila = usuarios.execute(
        text(_PROGRAMAS + " WHERE programa_id = :id"), {"id": programa_id}).first()
    if fila is None:
        return None
    _, resultados = _evaluar_lote(central, [fila])
    return _ficha_programa(fila, resultados[programa_de(fila)]) | {"cobertura": cobertura(central)}


def estado_equipo(central: Connection, usuarios: Connection, equipo_id) -> dict | None:
    equipo = usuarios.execute(
        text(_EQUIPOS + " WHERE equipo_id = :id"), {"id": equipo_id}).first()
    if equipo is None:
        return None
    filas = usuarios.execute(
        text(_PROGRAMAS + " WHERE p.equipo_id = :id ORDER BY nombre_original"),
        {"id": equipo_id}).all()
    _, resultados = _evaluar_lote(central, filas)
    propios = [(f, resultados[programa_de(f)]) for f in filas]
    propios.sort(key=lambda par: ESTADOS.index(par[1].estado))
    so = sistemas_de(central, usuarios, [equipo])[equipo.equipo_id]
    ficha = ficha_equipo(equipo, propios, so)
    ficha["sistema"]["fallas"] = [asdict(f) | {"requiere_pro": f.requiere_pro}
                                  for f in so.ordenadas[:20]]
    ficha["programas"] = [_ficha_programa(f, r, maximo=20) for f, r in propios]
    ficha["grupo"] = usuarios.execute(
        text("SELECT nombre FROM grupos WHERE grupo_id = :id"), {"id": equipo.grupo_id}).scalar()
    ficha["cobertura"] = cobertura(central)
    return ficha


def resumen_de(equipos, filas, resultados, grupos: dict, sistemas: dict) -> dict:
    """Totales, fichas y qué actualizar para un conjunto de equipos ya evaluado."""
    por_equipo: dict = {}
    fallas: dict = {}          # cve -> (falla, equipos afectados)
    acciones: dict = {}        # producto -> (estados, equipos)
    no_reconocidos: Counter = Counter()
    for fila in filas:
        r = resultados[programa_de(fila)]
        por_equipo.setdefault(fila.equipo_id, []).append((fila, r))
        if r.producto is None:
            no_reconocidos[fila.nombre_original] += 1
        if r.fallas:
            estados, afectados = acciones.setdefault(r.producto, (set(), set()))
            estados.add(r.estado)
            afectados.add(fila.equipo_id)
        for f in r.fallas:
            fallas.setdefault(f.cve, (f, set()))[1].add(fila.equipo_id)

    for equipo in equipos:
        so = sistemas[equipo.equipo_id]
        # Solo lo que se puede resolver actualizando entra en "qué hacer".
        if any(f.actualizable for f in so.fallas.values()):
            estados, afectados = acciones.setdefault("sistema:" + so.nombre, (set(), set()))
            estados.add(so.estado)
            afectados.add(equipo.equipo_id)
    fichas = [ficha_equipo(e, por_equipo.get(e.equipo_id, []), sistemas[e.equipo_id])
              for e in equipos]
    fichas.sort(key=lambda f: ESTADOS.index(f["estado"]))
    urgentes = sorted(fallas.values(), key=lambda par: (
        not par[0].en_kev, -len(par[1]), -(par[0].epss or 0), par[0].cve))
    cuenta = Counter(f["estado"] for f in fichas)
    ordenadas = sorted(fichas, key=lambda f: f["nombre"])
    lista = [{
        "producto": producto, "nombre": PRODUCTOS.get(producto, producto.removeprefix("sistema:")),
        "estado": peor(estados),
        "equipos": [{"equipo_id": f["equipo_id"], "nombre": f["nombre"]}
                    for f in ordenadas
                    if f["equipo_id"] in afectados],
        "grupos": sorted({grupos[f["grupo_id"]] for f in fichas if f["equipo_id"] in afectados}),
    } for producto, (estados, afectados) in acciones.items()]
    lista.sort(key=lambda a: (ESTADOS.index(a["estado"]), -len(a["equipos"]), a["nombre"]))
    return {
        "estado": peor(f["estado"] for f in fichas),
        "equipos_total": len(fichas),
        "por_estado": {e: cuenta[e] for e in ESTADOS},
        "sin_noticias": sum(f["viejo"] for f in fichas),
        "sin_soporte": sum(f["sistema"]["soporte"] == SIN_SOPORTE for f in fichas),
        "acciones": lista,
        "urgentes": [{"cve": f.cve, "en_kev": f.en_kev, "epss": f.epss, "equipos": len(q)}
                     for f, q in urgentes[:10]],
        "no_reconocidos": [{"nombre": n, "instalaciones": c}
                           for n, c in no_reconocidos.most_common()],
        "equipos": fichas,
    }


def evaluar_alcance(central: Connection, usuarios: Connection, grupo_id=None):
    """(equipos, programas, resultados, grupos) de un grupo o de toda la empresa."""
    grupos = dict(usuarios.execute(text("SELECT grupo_id, nombre FROM grupos ORDER BY nombre")).all())
    donde = {"equipos": "", "programas": ""}
    if grupo_id is not None:
        donde = {"equipos": " WHERE grupo_id = :id", "programas": " WHERE e.grupo_id = :id"}
    equipos = usuarios.execute(
        text(_EQUIPOS + donde["equipos"] + " ORDER BY nombre, identificador"),
        {"id": grupo_id}).all()
    filas = usuarios.execute(
        text(_PROGRAMAS + donde["programas"] + " ORDER BY nombre_original"), {"id": grupo_id}).all()
    _, resultados = _evaluar_lote(central, filas)
    return equipos, filas, resultados, grupos


def resumen_grupo(central: Connection, usuarios: Connection, grupo_id) -> dict | None:
    equipos, filas, resultados, grupos = evaluar_alcance(central, usuarios, grupo_id)
    if grupo_id not in grupos:
        return None
    return {"grupo_id": grupo_id, "nombre": grupos[grupo_id],
            **resumen_de(equipos, filas, resultados, grupos,
                         sistemas_de(central, usuarios, equipos)),
            "cobertura": cobertura(central)}


def resumen_empresa(central: Connection, usuarios: Connection) -> dict:
    """Todos los equipos evaluados una sola vez, con el total de cada grupo."""
    equipos, filas, resultados, grupos = evaluar_alcance(central, usuarios)
    total = resumen_de(equipos, filas, resultados, grupos, sistemas_de(central, usuarios, equipos))
    fichas = total.pop("equipos")
    total["grupos"] = []
    por_grupo: dict = {}
    for f in fichas:
        por_grupo.setdefault(f["grupo_id"], []).append(f)
    for grupo_id, nombre in grupos.items():
        propias = por_grupo.get(grupo_id, [])
        cuenta = Counter(f["estado"] for f in propias)
        total["grupos"].append({
            "grupo_id": grupo_id, "nombre": nombre, "equipos_total": len(propias),
            "por_estado": {e: cuenta[e] for e in ESTADOS}})
    return total | {"cobertura": cobertura(central)}


def detalles(central: Connection, cves) -> dict[str, dict]:
    """Lo que se sabe de cada CVE: detalle de CVE List y datos de CISA KEV."""
    lista = list(cves) or [""]
    salida = {c: {"descripcion": None, "cwes": [], "gravedad": None, "publicada": None,
                  "en_kev": False, "ransomware": None, "kev_agregada": None} for c in lista}
    for f in central.execute(text(
        "SELECT cve_id, descripcion, cwes, gravedad, publicada FROM detalles WHERE cve_id IN :c"
    ).bindparams(bindparam("c", expanding=True)), {"c": lista}):
        salida[f.cve_id].update(
            descripcion=f.descripcion, cwes=list(f.cwes), gravedad=f.gravedad,
            publicada=f.publicada.isoformat() if f.publicada else None)
    for f in central.execute(text(
        "SELECT cve_id, agregada, ransomware, cwes FROM kev WHERE cve_id IN :c"
    ).bindparams(bindparam("c", expanding=True)), {"c": lista}):
        d = salida[f.cve_id]
        d.update(en_kev=True, ransomware=f.ransomware,
                 kev_agregada=f.agregada.isoformat() if f.agregada else None,
                 cwes=list(dict.fromkeys(d["cwes"] + list(f.cwes or []))))
    return salida


def _correcciones(central: Connection, cve: str) -> list[dict]:
    """Qué versión corrige, por programa y distribución, según las reglas guardadas."""
    casos: dict = {}
    for r in central.execute(text(
        "SELECT producto, ecosistema, paquete, tipo, hasta, hasta_incluye FROM reglas "
        "WHERE cve_id = :c ORDER BY producto, ecosistema NULLS FIRST, paquete, hasta"), {"c": cve}):
        nombre = PRODUCTOS.get(r.producto, r.producto)
        if r.ecosistema:
            distro, version = r.ecosistema.split(":")
            nombre += tr(" en {distro} {version} (paquete {paquete})", distro=distro.capitalize(), version=version, paquete=r.paquete)
        elif r.paquete in ("esr", "classic"):
            nombre += " ESR" if r.paquete == "esr" else tr(" (rama clásica)")
        corrige, despues, estado = casos.setdefault(nombre, (set(), set(), set()))
        if r.tipo in ("corregida", "rango") and r.hasta:
            (despues if r.hasta_incluye else corrige).add(r.hasta)
        else:
            estado.add(r.tipo)
    salida = []
    for nombre, (corrige, despues, estado) in casos.items():
        if corrige:
            texto = tr("Actualizar a {v} o posterior", v=tr(" o ").join(sorted(corrige, key=_orden)))
        elif despues:
            texto = tr("Actualizar a una versión posterior a {v}", v=max(despues, key=_orden))
        elif estado == {"no_afecta"}:
            texto = tr("No está afectado")
        elif "sin_corregir" in estado:
            texto = tr("Sin corrección publicada")
        else:
            texto = tr("La fuente no dice qué versión la corrige")
        salida.append({"programa": nombre, "texto": texto})
    for r in central.execute(text(
        "SELECT ecosistema, paquete, corregida FROM avisos_paquetes WHERE cve_id = :c "
        "ORDER BY ecosistema, paquete LIMIT 60"), {"c": cve}):
        distro, version = r.ecosistema.split(":")
        salida.append({
            "programa": tr("Paquete {paquete} en {distro} {version}", paquete=r.paquete, distro=sistema.NOMBRES[distro], version=version),
            "texto": tr("No está afectado") if r.corregida == "0" else
            tr("Actualizar a {v} o posterior", v=r.corregida) if r.corregida else tr("Sin corrección publicada")})
    for r in central.execute(text(
        "SELECT producto, compilacion, max(revision) AS revision FROM parches_windows "
        "WHERE cve_id = :c GROUP BY producto, compilacion ORDER BY producto, compilacion"), {"c": cve}):
        salida.append({
            "programa": tr("{sistema}, compilación {c}", sistema=sistema.NOMBRES[r.producto], c=r.compilacion),
            "texto": tr("Actualizar a {v} o posterior", v=f"10.0.{r.compilacion}.{r.revision}")})
    return salida


def _orden(version: str):
    return versiones.numerica(version) or (), version


def ficha_falla(central: Connection, cve: str) -> dict:
    d = detalles(central, [cve])[cve]
    fuentes = [dict(f) for f in central.execute(text(
        "SELECT f.nombre, f.ultimo_exito FROM fuentes f WHERE f.fuente_id IN "
        "(SELECT fuente_id FROM reglas WHERE cve_id = :c UNION "
        "SELECT fuente_id FROM avisos_paquetes WHERE cve_id = :c UNION "
        "SELECT 'msrc' FROM parches_windows WHERE cve_id = :c) "
        "OR (f.fuente_id = 'kev' AND :k) OR (f.fuente_id = 'cvelist' AND :d) ORDER BY f.nombre"),
        {"c": cve, "k": d["en_kev"], "d": d["descripcion"] is not None}).mappings()]
    return d | {
        "atacante": consecuencias.de_kev(d["en_kev"], d["ransomware"])
        + (consecuencias.frases(d["cwes"]) or [tr(consecuencias.SIN_TIPO)]),
        "correcciones": _correcciones(central, cve),
        "de_donde": [f | {"nombre": _fuente(f["nombre"])} for f in fuentes],
    }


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
    del_sistema = sistema.filas_de_cve(central, cve)
    respuesta = {"afecta": NO_SE, "productos": sorted(productos_cve),
                 "afectados": [], "sin_confirmar": [], "motivos": []}
    if not productos_cve and not del_sistema:
        respuesta["motivos"].append(tr("Argos no tiene reglas para saber qué versiones afecta"))
        return respuesta
    if not equipos:
        respuesta["motivos"].append(tr("No hay equipos cargados"))
        return respuesta

    datos, resultados = _evaluar_lote(central, filas)
    por_equipo: dict = {}
    for fila in filas:
        programa = programa_de(fila)
        juicio = juzgar_cve(programa, resultados[programa], datos, cve)
        por_equipo.setdefault(fila.equipo_id, []).append((juicio, fila))

    grupos = dict(usuarios.execute(text("SELECT grupo_id, nombre FROM grupos")).all())
    sistemas = sistemas_de(central, usuarios, equipos)
    for equipo in equipos:
        propios = por_equipo.get(equipo.equipo_id, [])
        so = sistemas[equipo.equipo_id]
        del_so = sistema.juzgar(so, del_sistema, cve)
        base = {"equipo_id": equipo.equipo_id, "nombre": equipo.nombre,
                "grupo": grupos.get(equipo.grupo_id)}
        afectan = [f for j, f in propios if j == "afecta"]
        dudosos = [f for j, f in propios if j == NO_SE]
        en_so = []
        if del_so == "afecta":
            h = so.fallas[cve]
            en_so = [{"nombre": h.paquete or so.nombre, "version": h.instalada, "corrige": h.corrige}]
        if afectan or en_so:
            respuesta["afectados"].append(base | {"programas": [
                {"nombre": f.nombre_original, "version": f.version,
                 "corrige": next((x.corrige for x in resultados[programa_de(f)].fallas
                                  if x.cve == cve), None)} for f in afectan] + en_so})
        elif dudosos or del_so == NO_SE or (not propios and not so.con_paquetes):
            respuesta["sin_confirmar"].append(base | {"programas": [
                {"nombre": f.nombre_original, "version": f.version} for f in dudosos] + (
                [{"nombre": so.nombre, "version": equipo.compilacion}] if del_so == NO_SE else [])})

    if respuesta["afectados"]:
        respuesta["afecta"] = "si"
    elif not respuesta["sin_confirmar"]:
        respuesta["afecta"] = "no"
    if respuesta["sin_confirmar"]:
        respuesta["motivos"].append(
            tr("1 equipo sin poder confirmar") if len(respuesta["sin_confirmar"]) == 1
            else tr("{n} equipos sin poder confirmar", n=len(respuesta["sin_confirmar"])))
    return respuesta
