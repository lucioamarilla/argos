"""Reportes generados: el PDF y los datos con que se hizo."""
from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None

EMPRESA_ACTUAL = "nullif(current_setting('app.empresa_id', true), '')::uuid"


def upgrade() -> None:
    op.execute("""
        CREATE TABLE reportes (
            reporte_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            empresa_id uuid NOT NULL REFERENCES empresas ON DELETE CASCADE,
            grupo_id   uuid,
            tipo       text NOT NULL CHECK (tipo IN ('direccion', 'peligros', 'equipos')),
            alcance    text NOT NULL,
            creado     timestamptz NOT NULL,
            datos      jsonb NOT NULL,
            pdf        bytea NOT NULL,
            FOREIGN KEY (empresa_id, grupo_id)
                REFERENCES grupos (empresa_id, grupo_id) ON DELETE CASCADE
        )
    """)
    op.execute("CREATE INDEX ON reportes (empresa_id, creado)")
    op.execute("ALTER TABLE reportes ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE reportes FORCE ROW LEVEL SECURITY")
    op.execute(f"CREATE POLICY por_empresa ON reportes TO argos_api "
               f"USING (empresa_id = {EMPRESA_ACTUAL}) WITH CHECK (empresa_id = {EMPRESA_ACTUAL})")
    # Sin UPDATE: un reporte guardado no se cambia.
    op.execute("GRANT SELECT, INSERT, DELETE ON reportes TO argos_api")


def downgrade() -> None:
    op.execute("DROP TABLE reportes")
