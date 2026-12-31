"""Español, inglés y portugués. El texto en español es la clave; los otros dos, en `textos.py`.

El idioma es del pedido (cookie `argos_idioma`). Sin cookie, español.
"""
from contextvars import ContextVar
from http.cookies import SimpleCookie

from app.textos import TEXTOS

IDIOMAS = ("es", "en", "pt")
_actual: ContextVar[str] = ContextVar("idioma", default="es")


def actual() -> str:
    return _actual.get()


def fijar(idioma: str | None) -> None:
    _actual.set(idioma if idioma in IDIOMAS else "es")


def tr(texto: str, **valores) -> str:
    idioma = _actual.get()
    if idioma != "es" and texto in TEXTOS:
        texto = TEXTOS[texto][IDIOMAS.index(idioma) - 1]
    return texto.format(**valores) if valores else texto


def N_(texto: str) -> str:
    """Marca un texto que se traduce más tarde, al mostrarlo."""
    return texto


class IdiomaDelPedido:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http":
            galletas = SimpleCookie()
            try:
                galletas.load(dict(scope["headers"]).get(b"cookie", b"").decode("latin-1"))
            except Exception:       # una cookie ajena mal formada no rompe el pedido
                pass
            elegido = galletas.get("argos_idioma")
            fijar(elegido.value if elegido else None)
        await self.app(scope, receive, send)
