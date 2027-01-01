"""Descargas con tamaño máximo. Todo lo que llega de una fuente es no confiable."""
import http.client
import json
import os
import time
import urllib.request

MB = 1024 * 1024
AGENTE = "argos/0.2"


class _SoloHttps(urllib.request.HTTPRedirectHandler):
    """urllib sigue redirecciones a http: ahí cualquiera en el medio podría cambiar las reglas."""

    def redirect_request(self, pedido, fp, codigo, mensaje, cabeceras, destino):
        if not destino.startswith("https://"):
            raise ValueError(f"Redirección fuera de https: {destino[:80]}")
        return super().redirect_request(pedido, fp, codigo, mensaje, cabeceras, destino)


_ABRIDOR = urllib.request.build_opener(_SoloHttps)


def _pedir(url: str, datos: bytes | None = None):
    if not url.startswith("https://"):
        raise ValueError(f"Solo se aceptan direcciones https: {url[:80]}")
    pedido = urllib.request.Request(
        url, data=datos, headers={"User-Agent": AGENTE, "Accept": "application/json"}
    )
    return _ABRIDOR.open(pedido, timeout=120)


def bajar(url: str, maximo: int, intentos: int = 3) -> bytes:
    for intento in range(1, intentos + 1):
        try:
            with _pedir(url) as respuesta:
                cuerpo = respuesta.read(maximo + 1)
            if len(cuerpo) > maximo:
                raise ValueError(f"Respuesta más grande que {maximo // MB} MB: {url}")
            return cuerpo
        except (OSError, http.client.IncompleteRead) as error:
            # Un 404 no se arregla reintentando.
            if getattr(error, "code", None) == 404 or intento == intentos:
                raise
            time.sleep(10 * intento)


def bajar_json(url: str, maximo: int):
    return json.loads(bajar(url, maximo))


def bajar_a_archivo(url: str, destino: str, maximo: int) -> None:
    """Para archivos grandes: escribe de a pedazos y deja el destino solo si terminó."""
    parcial, total = destino + ".parcial", 0
    with _pedir(url) as respuesta, open(parcial, "wb") as salida:
        while pedazo := respuesta.read(MB):
            total += len(pedazo)
            if total > maximo:
                raise ValueError(f"Archivo más grande que {maximo // MB} MB: {url}")
            salida.write(pedazo)
    os.replace(parcial, destino)
