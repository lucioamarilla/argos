"""Tope al cuerpo de los pedidos, antes de que nadie lo lea entero en memoria."""
from starlette.responses import JSONResponse
from app.idioma import tr

# Solo la carga de equipos recibe algo grande (y controla además su propio límite).
TOPE, TOPE_CARGA = 64 * 1024, 6 * 1024 * 1024


class TopeDeCuerpo:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        tope = TOPE_CARGA if scope["path"] == "/carga" else TOPE
        declarado = dict(scope["headers"]).get(b"content-length")
        if declarado and (not declarado.isdigit() or int(declarado) > tope):
            return await JSONResponse({"detail": tr("El pedido es demasiado grande")}, 413)(
                scope, receive, send)
        leido = 0

        async def contado():
            nonlocal leido
            mensaje = await receive()
            leido += len(mensaje.get("body", b""))
            # Sin largo declarado: se corta como si el navegador se hubiera ido.
            return {"type": "http.disconnect"} if leido > tope else mensaje

        await self.app(scope, contado, send)
