"""Parches del sistema: avisos por paquete de cada distribución y revisiones de Windows."""
from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE avisos_paquetes (
            fuente_id  text NOT NULL REFERENCES fuentes,
            ecosistema text NOT NULL,
            paquete    text NOT NULL,
            cve_id     text NOT NULL,
            corregida  text,
            publicada  date
        )
    """)
    op.execute("CREATE INDEX ON avisos_paquetes (ecosistema, paquete)")
    op.execute("CREATE INDEX ON avisos_paquetes (cve_id)")
    op.execute("""
        CREATE TABLE parches_windows (
            lote        text NOT NULL,
            cve_id      text NOT NULL,
            producto    text NOT NULL,
            compilacion integer NOT NULL,
            revision    integer NOT NULL,
            publicada   date
        )
    """)
    op.execute("CREATE INDEX ON parches_windows (producto, compilacion)")
    op.execute("CREATE INDEX ON parches_windows (cve_id)")
    # Hay productos y tablas nuevas: que se vuelva a bajar todo. 13 h atrás sigue vigente.
    op.execute("UPDATE fuentes SET ultimo_exito = ultimo_exito - interval '13 hours', marca = NULL "
               "WHERE fuente_id IN ('msrc', 'cvelist', 'debian', 'ubuntu', 'mozilla', 'nvd') "
               "AND ultimo_exito > now() - interval '12 hours'")
    op.execute("UPDATE fuentes SET marca = NULL WHERE fuente_id IN ('msrc', 'cvelist')")


def downgrade() -> None:
    op.execute("DROP TABLE parches_windows")
    op.execute("DROP TABLE avisos_paquetes")
