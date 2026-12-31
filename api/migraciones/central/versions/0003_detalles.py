"""Descripción, tipo de falla (CWE) y gravedad por CVE; ransomware de CISA KEV."""
from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE detalles (
            cve_id      text PRIMARY KEY,
            descripcion text,
            cwes        text[] NOT NULL DEFAULT '{}',
            gravedad    real,
            publicada   date
        )
    """)
    # NULL = todavía no se sincronizó. false = CISA no informa que se haya usado en ransomware.
    op.execute("ALTER TABLE kev ADD COLUMN ransomware boolean, ADD COLUMN cwes text[]")
    # Que la sincronización las vuelva a bajar ya. 13 h atrás sigue siendo un dato vigente.
    op.execute("UPDATE fuentes SET ultimo_exito = ultimo_exito - interval '13 hours' "
               "WHERE fuente_id IN ('kev', 'cvelist')")
    op.execute("UPDATE fuentes SET marca = NULL WHERE fuente_id = 'cvelist'")


def downgrade() -> None:
    op.execute("ALTER TABLE kev DROP COLUMN ransomware, DROP COLUMN cwes")
    op.execute("DROP TABLE detalles")
