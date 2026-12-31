"""Cuatro empresas inventadas (10, 30, 50 y 100 PC).

    docker compose exec api python -m app.ficticios

Empresas y PC inventadas; versiones reales. La semilla es fija: siempre sale lo
mismo, y volver a correrlo actualiza en vez de duplicar.
"""
import hashlib
import json
import random

from app import carga, empresas, historial
from app.db import CENTRAL, USUARIOS, fijar_empresa, motor

SEMILLA = 2026
EMPRESAS = {
    "Cooperativa Los Ceibos (ficticia)": (10, ["Administración", "Depósito"]),
    "Estudio Arrieta & Paz (ficticia)": (30, ["Contable", "Legal", "Recepción"]),
    "Clínica del Parque Sur (ficticia)": (50, ["Admisión", "Consultorios", "Facturación"]),
    "Metalúrgica Tres Ríos (ficticia)": (100, ["Planta"]),
}
CABEZA = ("identificador;equipo;grupo;sistema;version_sistema;programa;version;origen;"
          "fecha_inventario;compilacion")

# programa -> (al día, atrasada, muy vieja)
_WINDOWS = {
    "Google Chrome": ("160.0.8195.45", "158.0.8127.36", "119.0.6045.105"),
    "Microsoft Edge": ("159.0.4402.78", "157.0.4341.57", "118.0.2088.102"),
    "Mozilla Firefox": ("162.0.2", "157.0.1", "115.15.0esr"),
    "7-Zip": ("26.07", "25.01", "16.03"),
    "Adobe Acrobat Reader": ("26.002.21901", "25.001.20693", "23.003.20284"),
}
# (sistema, versión) -> {(programa, origen): (al día, atrasada, muy vieja)}
_CHROME = {("Google Chrome", "fabricante"):
           ("160.0.8195.45-1", "158.0.8127.36-1", "124.0.6367.155-1")}
_LINUX = {
    ("ubuntu", "24.04"): _CHROME | {
        ("7zip", "distro"): ("23.01+dfsg-11ubuntu0.1~esm2", "23.01+dfsg-11ubuntu0.1~esm1",
                             "23.01+dfsg-11"),
        ("firefox", "snap"): ("162.0.2-1", "157.0.1-1", "131.0-1"),
    },
    ("ubuntu", "22.04"): _CHROME | {
        ("7zip", "distro"): ("21.07+dfsg-4ubuntu0.1~esm2", "21.07+dfsg-4ubuntu0.1~esm1",
                             "21.07+dfsg-4"),
    },
    ("debian", "12"): _CHROME | {
        ("firefox-esr", "distro"): ("153.9.0esr-1~deb12u1", "153.7.0esr-1~deb12u1",
                                    "128.3.0esr-1~deb12u1"),
        ("7zip", "distro"): ("22.01+really26.02+dfsg-0+deb12u1", "22.01+dfsg-8+deb12u1",
                             "22.01+dfsg-8"),
    },
    ("debian", "13"): {
        ("firefox-esr", "distro"): ("153.9.0esr-1~deb13u1", "153.8.0esr-1~deb13u1",
                                    "153.7.0esr-1~deb13u1"),
        ("7zip", "distro"): ("25.01+dfsg-1~deb13u1", "25.00+dfsg-1", "24.08+dfsg-1"),
    },
}
# Revisiones de Windows y paquetes reales: (al día, atrasada, muy vieja).
_REVISIONES = {"25H2": ("26200", 10251, 9974, 9711), "24H2": ("26100", 10251, 9974, 9711),
               "23H2": ("22631", 7711, 7517, 7219), "22H2": ("19045", 7943, 7807, 7663)}
_PAQUETES = {
    ("ubuntu", "24.04"): {
        "openssl": ("3.0.13-0ubuntu3.18", "3.0.13-0ubuntu3.11", "3.0.13-0ubuntu3.6"),
        "sudo": ("1.9.15p5-3ubuntu5.24.04.6", "1.9.15p5-3ubuntu5.24.04.3", "1.9.15p5-3ubuntu5.24.04.1"),
        "openssh": ("1:9.6p1-3ubuntu13.20", "1:9.6p1-3ubuntu13.15", "1:9.6p1-3ubuntu13.8")},
    ("ubuntu", "22.04"): {
        "openssl": ("3.0.2-0ubuntu1.31", "3.0.2-0ubuntu1.23", "3.0.2-0ubuntu1.20"),
        "sudo": ("1.9.9-1ubuntu2.9", "1.9.9-1ubuntu2.6", "1.9.9-1ubuntu2.5"),
        "openssh": ("1:8.9p1-3ubuntu0.18", "1:8.9p1-3ubuntu0.14", "1:8.9p1-3ubuntu0.11")},
    ("debian", "12"): {
        "openssl": ("3.0.22-1~deb12u2", "3.0.19-1~deb12u2", "3.0.17-1~deb12u3"),
        "sudo": ("1.9.13p3-1+deb12u4", "1.9.13p3-1+deb12u2", "1.9.13p3-1+deb12u2"),
        "openssh": ("1:9.2p1-2+deb12u10", "1:9.2p1-2+deb12u8", "1:9.2p1-2+deb12u5")},
    ("debian", "13"): {
        "openssl": ("3.5.7-1~deb13u3", "3.5.5-1~deb13u2", "3.5.1-1+deb13u1"),
        "sudo": ("1.9.16p2-3+deb13u8", "1.9.16p2-3+deb13u5", "1.9.16p2-3"),
        "openssh": ("1:10.0p1-7+deb13u3", "1:10.0p1-7+deb13u1", "1:10.0p1-1")},
}
_DESCONOCIDOS = [("WinRAR", "7.01"), ("VLC media player", "3.0.21"), ("Slack", "4.41.105"),
                 ("Zoom Workplace", "6.3.0"), ("Notepad++", "8.7.1")]

# Casos difíciles, en las primeras PC de cada empresa: (sistema, versión, programas).
_DIFICILES = [
    ("windows 11", "25H2", [("Google Chrome", "124.0.6367.201", "")]),     # justo en el límite
    ("windows 11", "25H2", [("Google Chrome", "124.0.6367.200", "")]),     # un número antes
    ("windows 11", "25H2", [("7-Zip", "24.09", ""), ("Mozilla Firefox", "131.0.2", "")]),
    ("windows 11", "25H2", [("Google Chrome", "", "")]),                   # versión vacía
    ("windows 11", "24H2", [("7-Zip", "veinticuatro", "")]),               # versión ilegible
    ("windows 11", "25H2", [("Programa Interno de Turnos", "2.1", "")]),   # desconocido
    ("windows 10", "22H2", [("Google Chrome", "160.0.8195.45", "")]),      # sin soporte
    ("ubuntu", "20.04", [("firefox", "136.0+build3-0ubuntu0.20.04.1", "distro")]),  # sin avisos
    ("ubuntu", "24.04", [("firefox", "1:1snap1-0ubuntu1", "distro")]),     # puente a snap
    ("debian", "11", []),                                                  # sin programas
]


def _programas(azar: random.Random, sistema: str, version_so: str) -> list[tuple]:
    perfil = azar.choices((0, 1, 2), weights=(55, 30, 15))[0]
    if sistema.startswith("windows"):
        disponibles = {(n, ""): v for n, v in _WINDOWS.items()}
    else:
        disponibles = _LINUX[(sistema, version_so)]
    elegidos = azar.sample(sorted(disponibles), azar.randint(1, min(4, len(disponibles))))
    lista = []
    for nombre, origen in elegidos:
        # No toda la PC está igual: a veces un programa quedó distinto que el resto.
        nivel = perfil if azar.random() < 0.85 else azar.randrange(3)
        lista.append((nombre, disponibles[(nombre, origen)][nivel], origen))
    if azar.random() < 0.3:
        nombre, version = azar.choice(_DESCONOCIDOS)
        lista.append((nombre, version, ""))
    return lista


def generar() -> dict[str, list[dict]]:
    """empresa -> equipos. Sin red ni reloj: depende solo de la semilla."""
    azar = random.Random(SEMILLA)
    del_sistema = random.Random(SEMILLA + 1)   # aparte, para no cambiar los programas
    salida = {}
    for empresa, (cantidad, grupos) in EMPRESAS.items():
        equipos = []
        for n in range(cantidad):
            if n < len(_DIFICILES):
                sistema, version_so, programas = _DIFICILES[n]
            else:
                sistema, version_so = azar.choices(
                    [("windows 11", "25H2"), ("windows 11", "24H2"), ("windows 11", "23H2"),
                     ("windows 10", "22H2"), ("ubuntu", "24.04"), ("ubuntu", "22.04"),
                     ("debian", "12"), ("debian", "13")],
                    weights=(40, 15, 5, 12, 12, 6, 6, 4))[0]
                programas = _programas(azar, sistema, version_so)
            grupo = grupos[n % len(grupos)]
            nivel = del_sistema.choices((0, 1, 2), weights=(60, 28, 12))[0]
            extra = {"compilacion": ""}
            if sistema.startswith("windows"):
                build, *revisiones = _REVISIONES[version_so]
                extra["compilacion"] = f"10.0.{build}.{revisiones[nivel]}"
            elif (sistema, version_so) in _PAQUETES and n >= len(_DIFICILES):
                extra["paquetes"] = [[p, v[nivel]]
                                     for p, v in _PAQUETES[sistema, version_so].items()]
            equipos.append(extra | {
                "identificador": hashlib.sha256(f"{empresa}:{n}".encode()).hexdigest()[:32],
                "equipo": f"{grupo[:3].upper()}-{n + 1:03}", "grupo": grupo,
                "sistema": sistema, "version_sistema": version_so,
                "fecha_inventario": f"2026-12-{azar.randint(1, 30):02}",
                "programas": [{"programa": p, "version": v, "origen": o}
                              for p, v, o in programas],
            })
        salida[empresa] = equipos
    return salida


def a_csv(equipos: list[dict]) -> str:
    filas = [CABEZA]
    for e in equipos:
        for p in e["programas"] or [{"programa": "", "version": "", "origen": ""}]:
            filas.append(";".join((
                e["identificador"], e["equipo"], e["grupo"], e["sistema"], e["version_sistema"],
                p["programa"], p["version"], p["origen"], e["fecha_inventario"],
                e["compilacion"])))
    return "\n".join(filas) + "\n"


def main() -> None:
    """Carga por el mismo camino que la interfaz, sin pasar por la red ni el login."""
    api = motor(USUARIOS, "api")
    for empresa, equipos in generar().items():
        with api.begin() as c:
            empresa_id = empresas.crear(c, empresa)
        con_paquetes = [e for e in equipos if "paquetes" in e]
        lecturas = [carga.leer_csv(a_csv([e for e in equipos if "paquetes" not in e]).encode())]
        lecturas += [carga.leer_json(json.dumps(e).encode()) for e in con_paquetes]
        creados = actualizados = errores = 0
        with motor(CENTRAL, "api").begin() as central, api.begin() as c:
            fijar_empresa(c, empresa_id)
            for lectura in lecturas:
                r = carga.guardar(c, empresa_id, lectura)
                creados += r["equipos_creados"]
                actualizados += r["equipos_actualizados"]
                errores += len(r["errores"])
            historial.registrar(central, c, empresa_id)
        print(f"{empresa}: {creados} creados, {actualizados} actualizados, {errores} errores")


if __name__ == "__main__":
    main()
