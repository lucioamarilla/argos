"""Qué podría pasar, con frases fijas según el tipo de falla (CWE) y CISA KEV.

Sin modelos de lenguaje. Siempre "podría": el tipo de falla dice qué es posible,
no qué va a pasar. Un CWE que no está acá no se interpreta.
"""
from app.idioma import N_, tr

_FRASES = {
    "Un atacante podría ejecutar código en la PC o tomar control del programa.":
        "78 94 95 119 120 121 122 123 124 129 134 415 416 434 502 787 788 823 824 825 843",
    "Un atacante podría leer información que no debería ver, como datos en memoria o archivos.":
        "125 126 127 200 201 203 209 359 497 908",
    "El programa podría dejar de funcionar o trabar la PC.":
        "400 401 404 476 617 674 770 772 834 835",
    "Un atacante podría saltear restricciones de seguridad o permisos.":
        "250 264 269 276 281 284 285 287 288 306 346 352 601 653 668 693 732 807 862 863 "
        "923 939 940 1025",
    "Una página o un archivo podrían engañar a quien usa la PC mostrando algo distinto de lo real.":
        "290 346 351 357 451 1007 1021",
    "Un atacante podría leer o escribir archivos fuera de la carpeta prevista.":
        "22 23 35 36 59 61 73 426 427",
    "Un atacante podría insertar instrucciones en páginas web y actuar en nombre del usuario.":
        "74 79 80 1321",
    "Datos preparados por un atacante podrían hacer que el programa se comporte de forma "
    "no prevista.":
        "20 129 190 191 193 197 362 367 369 457 665 681 682 704 754 755 909 1284",
}
_POR_CWE: dict[str, list[str]] = {}
for _frase, _codigos in _FRASES.items():
    for _codigo in _codigos.split():
        _POR_CWE.setdefault(f"CWE-{_codigo}", []).append(_frase)

SIN_TIPO = N_("No hay información sobre el tipo de falla.")


def frases(cwes) -> list[str]:
    """En orden de gravedad (el de _FRASES). Vacía si no se sabe."""
    encontradas = {f for c in cwes or () for f in _POR_CWE.get(c, ())}
    return [tr(f) for f in _FRASES if f in encontradas]


def de_kev(en_kev: bool, ransomware: bool | None) -> list[str]:
    if not en_kev:
        return []
    salida = [tr("Ya se usó en ataques reales, según CISA KEV.")]
    if ransomware:
        salida.append(tr("CISA informa que se usó en ataques de ransomware: los archivos podrían quedar cifrados y podrían pedir un rescate."))
    return salida
