"""El registro ya no lo aprueba nadie: se van la marca de revisor y los enlaces por correo."""
from alembic import op

revision = "0009"
down_revision = "0008"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("DROP TABLE enlaces")
    op.execute("ALTER TABLE cuentas DROP CONSTRAINT cuentas_empresa_id_cuenta_id_key")
    op.execute("ALTER TABLE cuentas DROP COLUMN revisor")


def downgrade() -> None:
    raise NotImplementedError("Volver atrás requiere restaurar una copia")
