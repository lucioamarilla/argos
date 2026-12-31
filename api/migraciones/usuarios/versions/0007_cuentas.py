"""Cuentas: cada persona pertenece a una empresa y tiene un rol."""
from alembic import op

revision = "0007"
down_revision = "0006"
branch_labels = None
depends_on = None

EMPRESA_ACTUAL = "nullif(current_setting('app.empresa_id', true), '')::uuid"


def upgrade() -> None:
    op.execute("""
        CREATE TABLE cuentas (
            cuenta_id     uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            empresa_id    uuid NOT NULL REFERENCES empresas ON DELETE CASCADE,
            correo        text NOT NULL UNIQUE CHECK (correo = lower(correo)),
            nombre        text NOT NULL,
            clave         text NOT NULL,
            rol           text NOT NULL CHECK (rol IN ('administrador', 'lectura')),
            activa        boolean NOT NULL DEFAULT true,
            debe_cambiar  boolean NOT NULL DEFAULT false,
            version       integer NOT NULL DEFAULT 1,
            ultimo_acceso timestamptz
        )
    """)
    op.execute("ALTER TABLE cuentas ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE cuentas FORCE ROW LEVEL SECURITY")
    op.execute(f"CREATE POLICY por_empresa ON cuentas TO argos_api "
               f"USING (empresa_id = {EMPRESA_ACTUAL}) WITH CHECK (empresa_id = {EMPRESA_ACTUAL})")
    # Para entrar todavía no se sabe la empresa: solo se puede leer la cuenta del correo dado.
    op.execute("CREATE POLICY para_entrar ON cuentas FOR SELECT TO argos_api "
               "USING (correo = current_setting('app.correo', true))")
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON cuentas TO argos_api")


def downgrade() -> None:
    op.execute("DROP TABLE cuentas")
