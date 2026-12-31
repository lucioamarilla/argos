"""Lectura de la base central (solo lectura) y búsqueda de un CVE."""
from datetime import datetime, timezone

from sqlalchemy import Connection, bindparam, text

from app.evaluacion import VIGENCIA_FUENTE, Datos, Regla
from app.lectores import es_cve
from app.idioma import tr


def cargar_datos(central: Connection, productos: set[str]) -> Datos:
    """Todo lo que hace falta para evaluar un lote de programas, en tres consultas."""
    filas = central.execute(text(
        "SELECT cve_id, fuente_id, tipo, producto, paquete, ecosistema, desde, hasta,"
        " hasta_incluye, publicada FROM reglas WHERE producto IN :p"
    ).bindparams(bindparam("p", expanding=True)), {"p": list(productos) or [""]})
    reglas = [Regla(*f[:9], publicada=f[9].isoformat() if f[9] else None) for f in filas]
    fuentes = dict(central.execute(text("SELECT fuente_id, ultimo_exito FROM fuentes")).all())
    cves = list({r.cve for r in reglas}) or [""]
    kev = set(central.execute(text("SELECT cve_id FROM kev")).scalars())
    epss = dict(central.execute(
        text("SELECT cve_id, probabilidad FROM epss WHERE cve_id IN :c")
        .bindparams(bindparam("c", expanding=True)), {"c": cves},
    ).all())
    return Datos(reglas, fuentes, kev, epss)


def buscar(central: Connection, usuarios: Connection, empresa_id, cve: str) -> dict:
    """Responde con lo guardado o encola el pedido.

    `usuarios` tiene que venir con la empresa ya fijada (app.db.fijar_empresa).
    estado: encontrada, no_encontrada, buscando o no_lo_se.
    """
    cve = (cve or "").strip().upper()
    if not es_cve(cve):
        raise ValueError(tr("No es un identificador CVE válido"))
    ahora = datetime.now(timezone.utc)
    guardada = central.execute(text(
        "SELECT encontrada, datos, consultada FROM consultas_cve WHERE cve_id = :c AND vence > :a"
    ), {"c": cve, "a": ahora}).first()
    propias = central.execute(text(
        "SELECT fuente_id, ultimo_exito FROM fuentes WHERE fuente_id IN ("
        "SELECT fuente_id FROM reglas WHERE cve_id = :c UNION "
        "SELECT fuente_id FROM avisos_paquetes WHERE cve_id = :c UNION "
        "SELECT 'msrc' FROM parches_windows WHERE cve_id = :c)"
    ), {"c": cve}).all()
    vigentes = sorted(f for f, t in propias if t and ahora - t <= VIGENCIA_FUENTE)
    if vigentes or (guardada and guardada.encontrada):
        kev = central.execute(text("SELECT agregada FROM kev WHERE cve_id = :c"), {"c": cve}).first()
        epss = central.execute(
            text("SELECT probabilidad FROM epss WHERE cve_id = :c"), {"c": cve}
        ).scalar()
        # Los CVE que llegaron por una distribución pueden no tener detalle todavía.
        falta = guardada is None and central.execute(
            text("SELECT 1 FROM detalles WHERE cve_id = :c"), {"c": cve}).first() is None
        return {
            "falta_detalle": falta and _encolar(usuarios, empresa_id, cve, ahora),
            "estado": "encontrada", "cve": cve, "fuentes": vigentes,
            "detalle": guardada.datos if guardada else None,
            "en_kev": kev is not None, "epss": epss,
        }
    if guardada:
        return {"estado": "no_encontrada", "cve": cve, "consultada": guardada.consultada}

    if _encolar(usuarios, empresa_id, cve, ahora):
        return {"estado": "buscando", "cve": cve}
    return {"estado": "no_lo_se", "cve": cve, "motivo": tr("No se pudo consultar la fuente")}


MAX_PENDIENTES = 20


def _encolar(usuarios: Connection, empresa_id, cve: str, ahora: datetime) -> bool:
    """Deja el pedido para la sincronización. False si acaba de fallar."""
    ultima = usuarios.execute(text(
        "SELECT estado, resuelta FROM cola_busquedas WHERE cve_id = :c "
        "ORDER BY creada DESC LIMIT 1"
    ), {"c": cve}).first()
    if ultima and ultima.estado == "error" and (ahora - ultima.resuelta).total_seconds() < 300:
        return False
    # Tope por empresa: la cola es una sola y la atiende un único proceso.
    pendientes = usuarios.execute(text(
        "SELECT count(*) FROM cola_busquedas WHERE estado = 'pendiente'")).scalar_one()
    if pendientes >= MAX_PENDIENTES:
        return False
    usuarios.execute(text(
        "INSERT INTO cola_busquedas (empresa_id, cve_id) VALUES (:e, :c) "
        "ON CONFLICT (empresa_id, cve_id) WHERE estado = 'pendiente' DO NOTHING"
    ), {"e": empresa_id, "c": cve})
    return True
