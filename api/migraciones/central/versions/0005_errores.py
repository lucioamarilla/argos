"""Último error de cada fuente, para mostrarlo en la pantalla Fuentes."""
from alembic import op

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE fuentes ADD COLUMN ultimo_error text, ADD COLUMN error_en timestamptz")


def downgrade() -> None:
    op.execute("ALTER TABLE fuentes DROP COLUMN ultimo_error, DROP COLUMN error_en")
