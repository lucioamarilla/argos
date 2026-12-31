"""Compara el motor con casos_conocidos.csv, resueltos a mano desde los avisos oficiales.

    docker compose exec api python -m app.medir

Sale con error si hay algún falso negativo o si no se pudo medir.
"""
import csv
import sys
from pathlib import Path

from app.busqueda import cargar_datos
from app.db import CENTRAL, motor
from app.evaluacion import Programa, evaluar

CASOS = Path(__file__).with_name("casos_conocidos.csv")


def leer_casos() -> list[dict]:
    with CASOS.open(encoding="utf-8", newline="") as archivo:
        return list(csv.DictReader(archivo, delimiter=";"))


def responder(caso: dict, datos) -> str:
    r = evaluar(Programa(caso["programa"], caso["version"], caso["origen"] or None,
                         caso["sistema"], caso["version_sistema"]), datos)
    if not caso["cve"]:
        return r.estado
    if any(f.cve == caso["cve"] for f in r.fallas):
        return "afecta"
    # Si no se pudo evaluar el programa, o el CVE quedó en duda, no se descartó nada.
    if caso["cve"] in r.inciertas or (r.estado == "no_lo_se" and not r.fallas):
        return "no_lo_se"
    return "no_afecta"


def clasificar(esperado: str, obtenido: str) -> str:
    if esperado == obtenido:
        return "acierto"
    if obtenido == "no_lo_se":
        return "no_lo_se"
    if esperado in ("afecta", "alerta") or (esperado == "no_lo_se" and
                                            obtenido in ("no_afecta", "sin_fallas_conocidas")):
        return "falso_negativo"
    return "falso_positivo"


def main() -> None:
    casos = leer_casos()
    with motor(CENTRAL, "api").connect() as conexion:
        datos = cargar_datos(conexion, {"chrome", "edge", "firefox", "7zip", "reader"})
    total = {"acierto": 0, "falso_positivo": 0, "falso_negativo": 0, "no_lo_se": 0}
    for caso in casos:
        obtenido = responder(caso, datos)
        tipo = clasificar(caso["esperado"], obtenido)
        total[tipo] += 1
        if tipo != "acierto":
            print(f"{tipo:15} caso {caso['caso']}: {caso['programa']} {caso['version']} "
                  f"{caso['cve']} esperado={caso['esperado']} obtenido={obtenido}")
    print(f"Casos: {len(casos)}  " + "  ".join(f"{k}: {v}" for k, v in total.items()))
    print("Fuentes: " + ", ".join(
        f"{f}={t:%Y-%m-%d %H:%M}" if t else f"{f}=nunca" for f, t in sorted(datos.fuentes.items())
    ))
    sys.exit(1 if total["falso_negativo"] else 0)


if __name__ == "__main__":
    main()
