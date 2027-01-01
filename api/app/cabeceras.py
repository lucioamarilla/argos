"""Cabeceras de seguridad en todas las respuestas. Va por fuera de todo lo demás."""
from starlette.datastructures import MutableHeaders
from starlette.responses import PlainTextResponse

FIJAS = {"X-Content-Type-Options": "nosniff", "Referrer-Policy": "same-origin",
         # No DENY: la web muestra sus propios PDF en un iframe.
         "X-Frame-Options": "SAMEORIGIN"}
CSP = ("default-src 'self'; img-src 'self' data:; font-src 'self' data:; "
       "style-src 'self' 'unsafe-inline'; object-src 'none'; base-uri 'none'; "
       "form-action 'self'; frame-ancestors 'self'")
# object-src 'none' puede romper el visor de PDF del navegador.
CSP_PDF = "frame-ancestors 'self'"


class CabecerasDeSeguridad:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        empezada = False

        async def con_cabeceras(mensaje):
            nonlocal empezada
            if mensaje["type"] == "http.response.start":
                empezada = True
                cabeceras = MutableHeaders(scope=mensaje)
                es_pdf = cabeceras.get("content-type", "").startswith("application/pdf")
                for nombre, valor in FIJAS.items():
                    cabeceras.setdefault(nombre, valor)
                cabeceras.setdefault("Content-Security-Policy", CSP_PDF if es_pdf else CSP)
            await send(mensaje)

        try:
            await self.app(scope, receive, con_cabeceras)
        except Exception:
            # El 500 de Starlette sale por fuera de este middleware: se contesta acá.
            if not empezada:
                await PlainTextResponse("Internal Server Error", 500)(scope, receive, con_cabeceras)
            raise
