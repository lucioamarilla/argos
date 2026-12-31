"""Fin de soporte de cada sistema, según las páginas oficiales (verificado 2026-12-31).

https://learn.microsoft.com/en-us/lifecycle/products/windows-11-home-and-pro
https://learn.microsoft.com/en-us/lifecycle/products/windows-11-enterprise-and-education
https://learn.microsoft.com/en-us/lifecycle/products/windows-10-home-and-pro
https://ubuntu.com/about/release-cycle
https://www.debian.org/releases/
"""
from datetime import date
from app.idioma import tr

CON_SOPORTE, SIN_SOPORTE, NO_SE = "con_soporte", "sin_soporte", "no_lo_se"

# (Home/Pro, Enterprise/Education). Si difieren y no se sabe la edición: no lo sé.
_WINDOWS_11 = {
    "21H2": (date(2023, 10, 10), date(2024, 10, 8)),
    "22H2": (date(2024, 10, 8), date(2025, 10, 14)),
    "23H2": (date(2025, 11, 11), date(2026, 11, 10)),
    "24H2": (date(2026, 10, 13), date(2027, 10, 12)),
    "25H2": (date(2027, 10, 12), date(2028, 10, 10)),
    "26H1": (date(2028, 3, 14), date(2029, 3, 13)),
    "26H2": (date(2028, 10, 9), date(2029, 10, 9)),
}
# Ubuntu publica solo mes y año: se toma el último día. Soporte estándar, sin Ubuntu Pro.
_UBUNTU = {"18.04": date(2023, 5, 31), "20.04": date(2025, 5, 31), "22.04": date(2027, 5, 31),
           "24.04": date(2029, 5, 31), "26.04": date(2031, 5, 31)}
# Fin del soporte extendido (seguridad), verificado en learn.microsoft.com/lifecycle.
_SERVER = {"2012": date(2023, 10, 10), "2012 R2": date(2023, 10, 10), "2016": date(2027, 1, 12),
           "2019": date(2029, 1, 9), "2022": date(2031, 10, 14), "2025": date(2034, 11, 14)}
# Red Hat, fin de "Maintenance support". Rocky y Alma siguen las mismas fechas.
_RHEL = {"7": date(2024, 6, 30), "8": date(2029, 5, 31), "9": date(2032, 5, 31),
         "10": date(2035, 5, 31)}
_CENTOS = {"7": date(2024, 6, 30)}
# Office: aviso aunque no haya datos de sus fallas (learn.microsoft.com/lifecycle).
OFFICE = {"2016": date(2025, 10, 14), "2019": date(2025, 10, 14), "2021": date(2026, 10, 13)}
# Incluye LTS.
_DEBIAN = {"10": date(2024, 6, 30), "11": date(2026, 8, 31), "12": date(2028, 6, 30),
           "13": date(2030, 6, 30)}


def soporte(sistema: str | None, version: str | None, hoy: date | None = None) -> tuple[str, str]:
    """(estado, explicación)."""
    hoy = hoy or date.today()
    sistema = " ".join((sistema or "").lower().split())
    version = (version or "").strip()
    fines: tuple[date, ...] | None = None
    aclaracion = ""
    if sistema in ("windows", "windows 10", "windows 11"):
        v = version.upper()
        if sistema == "windows 10":
            fines, aclaracion = (date(2025, 10, 14),), tr(" (salvo actualizaciones extendidas ESU)")
        elif sistema == "windows 11" and v in _WINDOWS_11:
            fines = _WINDOWS_11[v]
    elif sistema == "ubuntu" and version[:5] in _UBUNTU:
        fines, aclaracion = (_UBUNTU[version[:5]],), tr(" (sin contar Ubuntu Pro)")
    elif sistema == "debian" and version.split(".")[0] in _DEBIAN:
        fines = (_DEBIAN[version.split(".")[0]],)
    elif sistema == "windows server" and version.upper() in _SERVER:
        fines, aclaracion = (_SERVER[version.upper()],), tr(" (salvo actualizaciones pagas ESU)")
    elif sistema in ("rhel", "rocky", "almalinux") and version.split(".")[0] in _RHEL:
        fines = (_RHEL[version.split(".")[0]],)
    elif sistema == "centos" and version.split(".")[0] in _CENTOS:
        fines = (_CENTOS[version.split(".")[0]],)
    if fines is None:
        return NO_SE, tr("No se reconoce el sistema o su versión")
    if hoy > max(fines):
        return SIN_SOPORTE, tr("Sin soporte desde el {fecha}", fecha=f"{max(fines):%d/%m/%Y}") + aclaracion
    if hoy <= min(fines):
        return CON_SOPORTE, tr("Con soporte hasta el {fecha}", fecha=f"{min(fines):%d/%m/%Y}")
    return NO_SE, tr("Depende de la edición de Windows, que no se conoce")
