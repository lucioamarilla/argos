"""Historial: la última foto de cada empresa, lo que cambió y la cuenta por día.

La cola suma el pedido ACTUALIZAR (el botón "Actualizar ahora").
"""
from alembic import op

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None

EMPRESA_ACTUAL = "nullif(current_setting('app.empresa_id', true), '')::uuid"


def upgrade() -> None:
    op.execute("""
        CREATE TABLE fotos (
            empresa_id uuid PRIMARY KEY REFERENCES empresas ON DELETE CASCADE,
            tomada     timestamptz NOT NULL,
            datos      jsonb NOT NULL
        )
    """)
    op.execute("""
        CREATE TABLE eventos (
            evento_id  bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            empresa_id uuid NOT NULL REFERENCES empresas ON DELETE CASCADE,
            momento    timestamptz NOT NULL,
            tipo       text NOT NULL,
            nombre     text NOT NULL,
            equipos    text[] NOT NULL,
            fallas     integer NOT NULL,
            en_ataques integer NOT NULL
        )
    """)
    op.execute("CREATE INDEX ON eventos (empresa_id, momento DESC)")
    op.execute("""
        CREATE TABLE dias (
            empresa_id uuid NOT NULL REFERENCES empresas ON DELETE CASCADE,
            dia        date NOT NULL,
            en_ataques integer NOT NULL,
            equipos    integer NOT NULL,
            PRIMARY KEY (empresa_id, dia)
        )
    """)
    for tabla in ("fotos", "eventos", "dias"):
        op.execute(f"ALTER TABLE {tabla} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE {tabla} FORCE ROW LEVEL SECURITY")
        op.execute(f"CREATE POLICY por_empresa ON {tabla} TO argos_api "
                   f"USING (empresa_id = {EMPRESA_ACTUAL}) WITH CHECK (empresa_id = {EMPRESA_ACTUAL})")
        op.execute(f"GRANT SELECT, INSERT, UPDATE, DELETE ON {tabla} TO argos_api")
    op.execute("ALTER TABLE cola_busquedas DROP CONSTRAINT cola_cve_valido")
    op.execute("ALTER TABLE cola_busquedas ADD CONSTRAINT cola_cve_valido "
               "CHECK (cve_id ~ '^CVE-[0-9]{4}-[0-9]{4,7}$' OR cve_id = 'ACTUALIZAR')")


def downgrade() -> None:
    op.execute("DELETE FROM cola_busquedas WHERE cve_id = 'ACTUALIZAR'")
    op.execute("ALTER TABLE cola_busquedas DROP CONSTRAINT cola_cve_valido")
    op.execute("ALTER TABLE cola_busquedas ADD CONSTRAINT cola_cve_valido "
               "CHECK (cve_id ~ '^CVE-[0-9]{4}-[0-9]{4,7}$')")
    for tabla in ("dias", "eventos", "fotos"):
        op.execute(f"DROP TABLE {tabla}")
