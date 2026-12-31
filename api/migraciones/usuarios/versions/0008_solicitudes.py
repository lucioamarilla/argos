"""Solicitudes de acceso, enlaces para elegir la clave y la marca de revisor."""
from alembic import op

revision = "0008"
down_revision = "0007"
branch_labels = None
depends_on = None

EMPRESA_ACTUAL = "nullif(current_setting('app.empresa_id', true), '')::uuid"


def upgrade() -> None:
    # La marca se pone solo por consola: quien revisa ve las solicitudes de todos.
    op.execute("ALTER TABLE cuentas ADD COLUMN revisor boolean NOT NULL DEFAULT false")
    op.execute("ALTER TABLE cuentas ADD UNIQUE (empresa_id, cuenta_id)")
    # empresa_id es el que va a tener la empresa si se aprueba: todavía no existe.
    op.execute("""
        CREATE TABLE solicitudes (
            solicitud_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            empresa_id   uuid NOT NULL DEFAULT gen_random_uuid(),
            nombre       text NOT NULL,
            correo       text NOT NULL CHECK (correo = lower(correo)),
            empresa      text NOT NULL,
            estado       text NOT NULL DEFAULT 'sin_confirmar'
                         CHECK (estado IN ('sin_confirmar', 'pendiente', 'aprobada', 'rechazada')),
            codigo       text NOT NULL,
            intentos     integer NOT NULL DEFAULT 0,
            vence        timestamptz NOT NULL,
            creada       timestamptz NOT NULL DEFAULT now(),
            resuelta     timestamptz
        )
    """)
    op.execute("""
        CREATE TABLE enlaces (
            resumen    text PRIMARY KEY,
            empresa_id uuid NOT NULL REFERENCES empresas ON DELETE CASCADE,
            cuenta_id  uuid NOT NULL,
            vence      timestamptz NOT NULL,
            FOREIGN KEY (empresa_id, cuenta_id)
                REFERENCES cuentas (empresa_id, cuenta_id) ON DELETE CASCADE
        )
    """)
    for tabla, permitido in (
        # Quien pide acceso no tiene empresa: el módulo de solicitudes lo declara.
        ("solicitudes", f"empresa_id = {EMPRESA_ACTUAL} "
                        "OR current_setting('app.solicitudes', true) = 'si'"),
        ("enlaces", f"empresa_id = {EMPRESA_ACTUAL}"),
    ):
        op.execute(f"ALTER TABLE {tabla} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE {tabla} FORCE ROW LEVEL SECURITY")
        op.execute(f"CREATE POLICY por_empresa ON {tabla} TO argos_api "
                   f"USING ({permitido}) WITH CHECK ({permitido})")
        op.execute(f"GRANT SELECT, INSERT, UPDATE, DELETE ON {tabla} TO argos_api")


def downgrade() -> None:
    op.execute("DROP TABLE enlaces")
    op.execute("DROP TABLE solicitudes")
    op.execute("ALTER TABLE cuentas DROP COLUMN revisor")
    op.execute("ALTER TABLE cuentas DROP CONSTRAINT cuentas_empresa_id_cuenta_id_key")
