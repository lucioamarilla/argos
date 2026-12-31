"""Envío de correos por SMTP. Sin configurar, el registro queda apagado."""
import os
import smtplib
import ssl
from email.message import EmailMessage


class NoSePudo(Exception):
    pass


def _v(nombre: str) -> str:
    return (os.environ.get(nombre) or "").strip()


def configurado() -> bool:
    return all(_v(n) for n in ("ARGOS_SMTP_HOST", "ARGOS_CORREO_ORIGEN",
                               "ARGOS_CORREO_REVISION", "ARGOS_URL"))


def revision() -> str:
    """La casilla a la que llegan las solicitudes."""
    return _v("ARGOS_CORREO_REVISION")


def direccion(ruta: str) -> str:
    """Enlace a la interfaz. Sale de ARGOS_URL, nunca de lo que mande el navegador."""
    return f"{_v('ARGOS_URL').rstrip('/')}/#/{ruta}"


def enviar(para: str, asunto: str, cuerpo: str) -> None:
    mensaje = EmailMessage()
    mensaje["From"], mensaje["To"], mensaje["Subject"] = _v("ARGOS_CORREO_ORIGEN"), para, asunto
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
        raise NoSePudo("No se pudo mandar el correo") from error
