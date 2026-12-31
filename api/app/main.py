import logging
from functools import cache

from fastapi import FastAPI, Response
from sqlalchemy import text

from app.db import CENTRAL, USUARIOS, motor

app = FastAPI(title="Argos")
log = logging.getLogger("argos")


@cache
def motor_api(base: str):
    return motor(base, "api")


def responde(base: str) -> bool:
    try:
        with motor_api(base).connect() as conexion:
            conexion.execute(text("SELECT 1"))
        return True
    except Exception:
        log.exception("No se pudo consultar %s", base)
        return False


@app.get("/salud")
def salud(respuesta: Response):
    bases = {base: "ok" if responde(base) else "no responde" for base in (CENTRAL, USUARIOS)}
    bien = all(v == "ok" for v in bases.values())
    respuesta.status_code = 200 if bien else 503
    return {"estado": "ok" if bien else "error", "bases": bases}
