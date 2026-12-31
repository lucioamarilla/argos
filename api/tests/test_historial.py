from app.historial import comparar


def pc(version, cves, dudas=(), evaluado=True, nombre="PC-1"):
    return {"nombre": nombre, "alerta": False, "items": {"chrome": {
        "nombre": "Google Chrome", "version": version, "cves": list(cves),
        "dudas": list(dudas), "evaluado": evaluado}}}


def tipos(antes, ahora, publicadas=None):
    eventos = comparar({"q": antes}, {"q": ahora}, publicadas or {}, "2026-12-01")
    return {tipo: sorted(x["cves"]) for (tipo, _), x in eventos.items()}


def test_actualizar_el_programa_es_corregir():
    assert tipos(pc("1", ["A", "B"]), pc("2", ["B"])) == {"corregido": ["A"], "pendiente": ["B"]}


def test_una_falla_publicada_no_es_cambio_del_equipo():
    assert tipos(pc("1", []), pc("1", ["A"])) == {"nueva": ["A"]}


def test_si_la_fuente_la_saca_no_se_dice_corregida():
    assert tipos(pc("1", ["A"]), pc("1", [])) == {"retirada": ["A"]}


def test_si_la_version_nueva_no_se_puede_juzgar_no_se_dice_corregida():
    assert tipos(pc("1", ["A"]), pc("9", [], evaluado=False)) == {"sin_evaluar": ["A"]}
    assert tipos(pc("1", ["A", "B"]), pc("9", [], dudas=["A"])) == {
        "sin_evaluar": ["A"], "corregido": ["B"]}


def test_al_cambiar_de_version_distingue_lo_recien_publicado():
    assert tipos(pc("2", []), pc("1", ["A", "B"]), {"A": "2026-12-20", "B": "2024-01-01"}) == {
        "nueva": ["A"], "cambio": ["B"]}


def test_quitado_y_equipo_nuevo():
    sin = {"nombre": "PC-1", "alerta": False, "items": {}}
    assert tipos(pc("1", ["A"]), sin) == {"quitado": ["A"]}
    eventos = comparar({}, {"q": sin}, {}, "2026-12-01")
    assert list(eventos) == [("equipo_nuevo", "")]
