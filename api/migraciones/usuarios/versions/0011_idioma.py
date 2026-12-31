"""Idioma elegido por cada cuenta."""
from alembic import op

revision = "0011"
down_revision = "0010"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE cuentas ADD COLUMN idioma text NOT NULL DEFAULT 'es' "
               "CHECK (idioma IN ('es', 'en', 'pt'))")


def downgrade() -> None:
    op.execute("ALTER TABLE cuentas DROP COLUMN idioma")
