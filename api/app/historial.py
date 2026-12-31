"""Qué se corrigió, qué apareció y qué sigue pendiente.

Se guarda la última foto de cada empresa y lo que cambió respecto de la anterior.
"Corregido" solo si cambió lo instalado y la falla ya no está; si la lista cambió sin
que cambie el equipo, la novedad es de las fuentes y se dice así.
"""
import hashlib
import json
from datetime import datetime, timezone

from sqlalchemy import Connection, text

from app import consultas
from app.evaluacion import ALERTA, NO_SE
from app.reportes import ZONA
from app.idioma import tr

# Orden en que se muestran dentro de una misma foto.
TIPOS = ("inicio", "corregido", "nueva", "cambio", "sin_evaluar", "retirada", "quitado",
         "equipo_nuevo", "pendiente")


def _firma(*partes) -> str:
    return hashlib.sha256(repr(partes).encode()).hexdigest()[:16]


def tomar(central: Connection, usuarios: Connection) -> tuple[dict, set]:
    """(foto, fallas usadas en ataques) de la empresa fijada en la transacción."""
    # La foto anota cuáles se usan en ataques: al corregirse ya no están en la siguiente.
    equipos, filas, resultados, _ = consultas.evaluar_alcance(central, usuarios)
    sistemas = consultas.sistemas_de(central, usuarios, equipos)
    kev: set = set()
    paquetes: dict = {}
    for f in usuarios.execute(text(
            "SELECT equipo_id, paquete, version FROM paquetes_instalados ORDER BY 1, 2, 3")):
        paquetes.setdefault(f.equipo_id, []).append((f.paquete, f.version))
    por_equipo: dict = {}
    for fila in filas:
        por_equipo.setdefault(fila.equipo_id, []).append(
            (fila, resultados[consultas.programa_de(fila)]))

    foto = {}
    for e in equipos:
        so = sistemas[e.equipo_id]
        propios = por_equipo.get(e.equipo_id, [])
        juntos: dict = {}
        for _, r in propios:
            if r.producto is None:
                continue
            x = juntos.setdefault(r.producto, {"v": set(), "c": set(), "d": set(), "e": []})
            x["v"].add(r.version or "")
            x["c"].update(f.cve for f in r.fallas)
            x["d"].update(r.inciertas)
            x["e"].append(r.estado)
            kev.update(f.cve for f in r.fallas if f.en_kev)
        items = {
            producto: {"nombre": consultas.PRODUCTOS[producto], "version": " y ".join(sorted(x["v"])),
                       "cves": sorted(x["c"]), "dudas": sorted(x["d"]),
                       "evaluado": bool(x["c"]) or NO_SE not in x["e"]}
            for producto, x in juntos.items()}
        # Del sistema, lo accionable y lo que se usa en ataques: el resto es ruido diario.
        items["sistema"] = {
            "nombre": so.nombre,
            "version": _firma(e.compilacion, e.kernel_paquete, paquetes.get(e.equipo_id)),
            "cves": sorted(c for c, f in so.fallas.items() if f.actualizable or f.en_kev),
            "dudas": [], "evaluado": so.evaluado}
        kev.update(c for c, f in so.fallas.items() if f.en_kev)
        for item in items.values():
            item["kev"] = [c for c in item["cves"] if c in kev]
        foto[str(e.equipo_id)] = {
            "nombre": e.nombre, "items": items,
            "alerta": consultas.ficha_equipo(e, propios, so)["estado"] == ALERTA}
    return foto, kev


def comparar(antes: dict, ahora_: dict, publicadas: dict, desde: str) -> dict:
    """{(tipo, nombre): {"equipos": set, "cves": set}} entre dos fotos."""
    eventos: dict = {}

    def sumar(tipo, nombre, equipo, cves=()):
        x = eventos.setdefault((tipo, nombre), {"equipos": set(), "cves": set()})
        x["equipos"].add(equipo)
        x["cves"].update(cves)

    for equipo_id, actual in ahora_.items():
        previo = antes.get(equipo_id)
        equipo = actual["nombre"]
        if previo is None:
            sumar("equipo_nuevo", "", equipo)
            continue
        for clave in previo["items"].keys() | actual["items"].keys():
            a, b = previo["items"].get(clave), actual["items"].get(clave)
            if b is None:
                if a["cves"]:
                    sumar("quitado", a["nombre"], equipo, a["cves"])
                continue
            viejas = set(a["cves"]) if a else set()
            nuevas = set(b["cves"])
            cambio = a is None or a["version"] != b["version"]
            fuera = viejas - nuevas
            if fuera and not b["evaluado"]:
                sumar("sin_evaluar", b["nombre"], equipo, fuera)
            elif fuera and cambio:
                # Si ahora no se sabe si la nueva versión la tiene, no está corregida.
                if dudosas := fuera & set(b["dudas"]):
                    sumar("sin_evaluar", b["nombre"], equipo, dudosas)
                if fuera - set(b["dudas"]):
                    sumar("corregido", b["nombre"], equipo, fuera - set(b["dudas"]))
            elif fuera:
                sumar("retirada", b["nombre"], equipo, fuera)
            if entran := nuevas - viejas:
                if not cambio:
                    sumar("nueva", b["nombre"], equipo, entran)
                else:
                    recientes = {c for c in entran if (publicadas.get(c) or "") > desde}
                    if recientes:
                        sumar("nueva", b["nombre"], equipo, recientes)
                    if entran - recientes:
                        sumar("cambio", b["nombre"], equipo, entran - recientes)
            if sigue := viejas & nuevas:
                sumar("pendiente", b["nombre"], equipo, sigue)
    return eventos


def registrar(central: Connection, usuarios: Connection, empresa_id,
              ahora: datetime | None = None) -> None:
    """Saca la foto, anota lo que cambió y la reemplaza."""
    ahora = ahora or datetime.now(timezone.utc)
    # Dos cargas a la vez de la misma empresa anotarían dos veces lo mismo.
    usuarios.execute(text("SELECT pg_advisory_xact_lock(hashtext(:e))"), {"e": str(empresa_id)})
    previa = usuarios.execute(text("SELECT tomada, datos FROM fotos")).first()
    foto, kev = tomar(central, usuarios)
    if not foto:
        return

    if previa is None:
        eventos = {("inicio", ""): {"equipos": {e["nombre"] for e in foto.values()}, "cves": set()}}
    else:
        nuevas = {c for e in foto.values() for i in e["items"].values() for c in i["cves"]}
        publicadas = {c: d.isoformat() for c, d in central.execute(text(
            "SELECT cve_id, publicada FROM detalles WHERE cve_id = ANY(:c) AND publicada IS NOT NULL"
        ), {"c": list(nuevas)})}
        eventos = comparar(previa.datos, foto, publicadas, previa.tomada.date().isoformat())
        kev |= {c for e in previa.datos.values() for i in e["items"].values() for c in i["kev"]}
    # Si no cambió nada, no se repite lo pendiente en cada foto.
    if any(tipo != "pendiente" for tipo, _ in eventos):
        usuarios.execute(text(
            "INSERT INTO eventos (empresa_id, momento, tipo, nombre, equipos, fallas, en_ataques) "
            "VALUES (:e, :m, :t, :n, :q, :f, :k)"
        ), [{"e": empresa_id, "m": ahora, "t": tipo, "n": nombre, "q": sorted(x["equipos"]),
             "f": len(x["cves"]), "k": len(x["cves"] & kev)}
            for (tipo, nombre), x in eventos.items()])

    usuarios.execute(text(
        "INSERT INTO fotos VALUES (:e, :m, CAST(:d AS jsonb)) ON CONFLICT (empresa_id) "
        "DO UPDATE SET tomada = excluded.tomada, datos = excluded.datos"
    ), {"e": empresa_id, "m": ahora, "d": json.dumps(foto)})
    usuarios.execute(text(
        "INSERT INTO dias VALUES (:e, :d, :k, :n) ON CONFLICT (empresa_id, dia) "
        "DO UPDATE SET en_ataques = excluded.en_ataques, equipos = excluded.equipos"
    ), {"e": empresa_id, "d": ahora.astimezone(ZONA).date(),
        "k": sum(e["alerta"] for e in foto.values()), "n": len(foto)})


def ver(central: Connection, usuarios: Connection, empresa_id) -> dict:
    """El historial. Si las fuentes se actualizaron después de la última foto, saca otra."""
    tomada = usuarios.execute(text("SELECT tomada FROM fotos")).scalar_one_or_none()
    ultima = central.execute(text("SELECT max(ultimo_exito) FROM fuentes")).scalar_one()
    if tomada is None or (ultima and ultima > tomada):
        registrar(central, usuarios, empresa_id)

    eventos = [dict(f) for f in usuarios.execute(text(
        "SELECT momento, tipo, nombre, equipos, fallas, en_ataques FROM eventos "
        "ORDER BY momento DESC, evento_id LIMIT 200")).mappings()]
    for e in eventos:
        e["nombre"] = tr(e["nombre"]) if e["nombre"] else ""
    eventos.sort(key=lambda e: (-e["momento"].timestamp(), TIPOS.index(e["tipo"]),
                                -e["en_ataques"], e["nombre"]))
    # Una barra por semana: el último día con datos de cada una de las últimas seis.
    semanas: dict = {}
    for dia, k, n in usuarios.execute(text(
            "SELECT dia, en_ataques, equipos FROM dias WHERE dia > current_date - 42 ORDER BY dia")):
        semanas[dia.isocalendar()[:2]] = {"dia": dia, "en_ataques": k, "equipos": n}
    return {"eventos": eventos, "semanas": list(semanas.values()),
            "cobertura": consultas.cobertura(central)}
