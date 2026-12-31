"""Lo que trae el script de inventario: revisión del sistema, kernel, paquetes y avisos."""
from alembic import op

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None

EMPRESA_ACTUAL = "nullif(current_setting('app.empresa_id', true), '')::uuid"


def upgrade() -> None:
    op.execute("""
        ALTER TABLE equipos
            ADD COLUMN compilacion text,
            ADD COLUMN kernel text,
            ADD COLUMN kernel_paquete text,
            ADD COLUMN avisos text[] NOT NULL DEFAULT '{}',
            ADD COLUMN visto timestamptz
    """)
    op.execute("""
        CREATE TABLE paquetes_instalados (
            empresa_id uuid NOT NULL REFERENCES empresas ON DELETE CASCADE,
            equipo_id  uuid NOT NULL,
            paquete    text NOT NULL,
            version    text NOT NULL,
            PRIMARY KEY (empresa_id, equipo_id, paquete, version),
            FOREIGN KEY (empresa_id, equipo_id)
                REFERENCES equipos (empresa_id, equipo_id) ON DELETE CASCADE
        )
    """)
    op.execute("ALTER TABLE paquetes_instalados ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE paquetes_instalados FORCE ROW LEVEL SECURITY")
    op.execute(f"CREATE POLICY por_empresa ON paquetes_instalados TO argos_api "
               f"USING (empresa_id = {EMPRESA_ACTUAL}) WITH CHECK (empresa_id = {EMPRESA_ACTUAL})")
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON paquetes_instalados TO argos_api")


def downgrade() -> None:
    op.execute("DROP TABLE paquetes_instalados")
    op.execute("ALTER TABLE equipos DROP COLUMN compilacion, DROP COLUMN kernel, "
               "DROP COLUMN kernel_paquete, DROP COLUMN avisos, DROP COLUMN visto")
