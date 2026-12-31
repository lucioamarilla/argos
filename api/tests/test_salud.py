from fastapi.testclient import TestClient

from app import main


def test_salud_ok():
    r = TestClient(main.app).get("/salud")
    assert r.status_code == 200
    assert r.json()["estado"] == "ok"
    assert set(r.json()["bases"].values()) == {"ok"}


def test_salud_no_dice_ok_si_una_base_no_responde(monkeypatch):
    monkeypatch.setattr(main, "responde", lambda base: base == main.USUARIOS)
    r = TestClient(main.app).get("/salud")
    assert r.status_code == 503
    assert r.json()["estado"] == "error"
