"""La cola pide CVE puntuales."""
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE cola_busquedas RENAME COLUMN consulta TO cve_id")
    op.execute(
        "ALTER TABLE cola_busquedas ADD CONSTRAINT cola_cve_valido "
        "CHECK (cve_id ~ '^CVE-[0-9]{4}-[0-9]{4,7}$')"
    )
    op.execute(
        "CREATE UNIQUE INDEX cola_pendiente_unica ON cola_busquedas (empresa_id, cve_id) "
        "WHERE estado = 'pendiente'"
    )


def downgrade() -> None:
    op.execute("DROP INDEX cola_pendiente_unica")
    op.execute("ALTER TABLE cola_busquedas DROP CONSTRAINT cola_cve_valido")
    op.execute("ALTER TABLE cola_busquedas RENAME COLUMN cve_id TO consulta")
