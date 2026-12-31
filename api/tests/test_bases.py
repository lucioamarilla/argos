import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from app.db import CENTRAL

ALTA = "INSERT INTO fuentes (fuente_id, nombre) VALUES ('prueba', 'Prueba')"


def test_la_api_solo_lee_la_base_central(conectar):
    c = conectar(CENTRAL, "api")
    c.execute(text("SELECT * FROM fuentes"))
    for sql in (ALTA, "UPDATE fuentes SET nombre = 'z'", "DELETE FROM fuentes",
                "CREATE TABLE intrusa (x int)"):
        with pytest.raises(DBAPIError) as error, c.begin_nested():
            c.execute(text(sql))
        assert error.value.orig.sqlstate == "42501", sql


def test_la_sincronizacion_escribe_la_base_central(conectar):
    c = conectar(CENTRAL, "sync")
    assert c.execute(text(ALTA)).rowcount == 1
