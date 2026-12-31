"""Códigos por correo, freno de intentos, registro de actividad y nombre elegido de un equipo."""
from alembic import op

revision = "0010"
down_revision = "0009"
branch_labels = None
depends_on = None

EMPRESA_ACTUAL = "nullif(current_setting('app.empresa_id', true), '')::uuid"


def upgrade() -> None:
    op.execute("ALTER TABLE equipos ADD COLUMN renombrado boolean NOT NULL DEFAULT false")
    op.execute("ALTER TABLE cuentas ADD UNIQUE (empresa_id, cuenta_id)")
    op.execute("""
        CREATE TABLE codigos (
            empresa_id uuid NOT NULL REFERENCES empresas ON DELETE CASCADE,
            cuenta_id  uuid NOT NULL,
            proposito  text NOT NULL CHECK (proposito IN ('entrar', 'recuperar', 'clave', 'correo')),
            resumen    text NOT NULL,
            dato       text,
            intentos   integer NOT NULL DEFAULT 0,
            vence      timestamptz NOT NULL,
            PRIMARY KEY (cuenta_id, proposito),
            FOREIGN KEY (empresa_id, cuenta_id)
                REFERENCES cuentas (empresa_id, cuenta_id) ON DELETE CASCADE
        )
    """)
    # Se frena antes de saber la empresa: empresa_id queda en cero y la clave va resumida.
    op.execute("""
        CREATE TABLE frenos (
            empresa_id uuid NOT NULL DEFAULT '00000000-0000-0000-0000-000000000000',
            clave      text NOT NULL,
            momento    timestamptz NOT NULL DEFAULT now()
        )
    """)
    op.execute("CREATE INDEX ON frenos (clave, momento)")
    op.execute("""
        CREATE TABLE actividad (
            actividad_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            empresa_id   uuid NOT NULL REFERENCES empresas ON DELETE CASCADE,
            momento      timestamptz NOT NULL DEFAULT now(),
            quien        text NOT NULL,
            accion       text NOT NULL,
            detalle      text NOT NULL DEFAULT ''
        )
    """)
    op.execute("CREATE INDEX ON actividad (empresa_id, momento DESC)")
    for tabla, permitido, permisos in (
        ("codigos", f"empresa_id = {EMPRESA_ACTUAL}", "SELECT, INSERT, UPDATE, DELETE"),
        ("frenos", "current_setting('app.frenos', true) = 'si'", "SELECT, INSERT, DELETE"),
        # La API no puede corregir ni borrar lo anotado.
        ("actividad", f"empresa_id = {EMPRESA_ACTUAL}", "SELECT, INSERT"),
    ):
        op.execute(f"ALTER TABLE {tabla} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE {tabla} FORCE ROW LEVEL SECURITY")
        op.execute(f"CREATE POLICY por_empresa ON {tabla} TO argos_api "
                   f"USING ({permitido}) WITH CHECK ({permitido})")
        op.execute(f"GRANT {permisos} ON {tabla} TO argos_api")


def downgrade() -> None:
    for tabla in ("actividad", "frenos", "codigos"):
        op.execute(f"DROP TABLE {tabla}")
    op.execute("ALTER TABLE cuentas DROP CONSTRAINT cuentas_empresa_id_cuenta_id_key")
    op.execute("ALTER TABLE equipos DROP COLUMN renombrado")
