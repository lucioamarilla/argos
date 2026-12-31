"""Envío de correos por SMTP. Sin configurar, el registro queda apagado."""
import os
import smtplib
import ssl
from email.message import EmailMessage
from app.idioma import tr


class NoSePudo(Exception):
    pass


def _v(nombre: str) -> str:
    return (os.environ.get(nombre) or "").strip()


def configurado() -> bool:
    return all(_v(n) for n in ("ARGOS_SMTP_HOST", "ARGOS_CORREO_ORIGEN"))


def soporte() -> str:
    """A dónde escribe una persona que necesita ayuda. Vacío si no se configuró."""
    return _v("ARGOS_CORREO_SOPORTE")


def enviar(para: str, asunto: str, cuerpo: str) -> None:
    mensaje = EmailMessage()
    mensaje["From"], mensaje["To"], mensaje["Subject"] = _v("ARGOS_CORREO_ORIGEN"), para, asunto
    if soporte():
        mensaje["Reply-To"] = soporte()
        cuerpo += "\n\n" + tr("¿Necesitás ayuda? Escribí a {soporte}", soporte=soporte())
    mensaje.set_content(cuerpo)
    # starttls (por defecto), ssl, o "no" para el buzón de prueba local.
    modo = _v("ARGOS_SMTP_SEGURIDAD") or "starttls"
    host, puerto = _v("ARGOS_SMTP_HOST"), int(_v("ARGOS_SMTP_PUERTO") or 587)
    try:
        opciones = {"context": ssl.create_default_context()} if modo == "ssl" else {}
        clase = smtplib.SMTP_SSL if modo == "ssl" else smtplib.SMTP
        with clase(host, puerto, timeout=10, **opciones) as smtp:
            if modo == "starttls":
                smtp.starttls(context=ssl.create_default_context())
            if _v("ARGOS_SMTP_USUARIO"):
                smtp.login(_v("ARGOS_SMTP_USUARIO"), os.environ.get("ARGOS_SMTP_CLAVE", ""))
            smtp.send_message(mensaje)
    except (OSError, smtplib.SMTPException) as error:
        raise NoSePudo(tr("No se pudo mandar el correo")) from error
