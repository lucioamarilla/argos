"""Fecha del inventario y listado de empresas (no hay login)."""
from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE equipos ADD COLUMN fecha_inventario date")
    # Solo lectura, solo `empresas`, y solo si la transacción lo pide.
    op.execute(
        "CREATE POLICY listado ON empresas FOR SELECT TO argos_api "
        "USING (current_setting('app.listar_empresas', true) = 'si')"
    )


def downgrade() -> None:
    op.execute("DROP POLICY listado ON empresas")
    op.execute("ALTER TABLE equipos DROP COLUMN fecha_inventario")
