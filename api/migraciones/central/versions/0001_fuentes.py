"""Base central: registro de fuentes. El resto del esquema llega en la etapa 2."""
from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE fuentes (
            fuente_id      text PRIMARY KEY,
            nombre         text NOT NULL,
            ultimo_exito   timestamptz,
            cobertura_desde date
        )
    """)
    # La API solo lee; solo escribe la sincronización. Las tablas futuras heredan lo mismo.
    op.execute("GRANT SELECT ON fuentes TO argos_api")
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON fuentes TO argos_sync")
    op.execute("ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT ON TABLES TO argos_api")
    op.execute(
        "ALTER DEFAULT PRIVILEGES IN SCHEMA public "
        "GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO argos_sync"
    )


def downgrade() -> None:
    op.execute("DROP TABLE fuentes")
