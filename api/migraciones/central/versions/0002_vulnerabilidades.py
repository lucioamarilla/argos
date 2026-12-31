"""Reglas por fuente, CISA KEV, EPSS y consultas puntuales de CVE."""
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # marca: hasta dónde llegó la última sincronización de cada fuente.
    op.execute("ALTER TABLE fuentes ADD COLUMN marca jsonb")
    # Cada fuente conserva lo suyo: si dos difieren, quedan las dos.
    # lote: documento del que salió la regla, para poder reemplazarlo entero.
    op.execute("""
        CREATE TABLE reglas (
            regla_id      bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            fuente_id     text NOT NULL REFERENCES fuentes,
            lote          text NOT NULL,
            cve_id        text NOT NULL CHECK (cve_id ~ '^CVE-[0-9]{4}-[0-9]{4,7}$'),
            tipo          text NOT NULL CHECK (tipo IN
                          ('rango','exacta','corregida','sin_corregir','no_afecta','sin_dato')),
            producto      text NOT NULL,
            paquete       text,
            ecosistema    text,
            desde         text,
            hasta         text,
            hasta_incluye boolean NOT NULL DEFAULT false,
            publicada     date
        )
    """)
    op.execute("CREATE INDEX ON reglas (producto, ecosistema)")
    op.execute("CREATE INDEX ON reglas (fuente_id, lote)")
    op.execute("CREATE INDEX ON reglas (cve_id)")
    op.execute("CREATE TABLE kev (cve_id text PRIMARY KEY, agregada date)")
    op.execute("CREATE TABLE epss (cve_id text PRIMARY KEY, probabilidad real NOT NULL, fecha date)")
    op.execute("""
        CREATE TABLE consultas_cve (
            cve_id     text PRIMARY KEY,
            encontrada boolean NOT NULL,
            datos      jsonb,
            consultada timestamptz NOT NULL,
            vence      timestamptz NOT NULL
        )
    """)


def downgrade() -> None:
    for tabla in ("consultas_cve", "epss", "kev", "reglas"):
        op.execute(f"DROP TABLE {tabla}")
    op.execute("ALTER TABLE fuentes DROP COLUMN marca")
