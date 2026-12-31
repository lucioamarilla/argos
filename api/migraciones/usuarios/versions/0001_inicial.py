"""Empresas, grupos, equipos, programas instalados y cola de búsquedas, con RLS."""
from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None

TABLAS = ["empresas", "grupos", "equipos", "programas_instalados", "cola_busquedas"]

# Sin empresa fijada en la transacción, current_setting da NULL o '' y no pasa ninguna fila.
EMPRESA_ACTUAL = "nullif(current_setting('app.empresa_id', true), '')::uuid"


def upgrade() -> None:
    op.execute("""
        CREATE TABLE empresas (
            empresa_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            nombre     text NOT NULL
        )
    """)
    # Las claves foráneas incluyen empresa_id: la verificación de una FK saltea RLS,
    # así que sin esto una empresa podría colgar filas de otra.
    op.execute("""
        CREATE TABLE grupos (
            grupo_id   uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            empresa_id uuid NOT NULL REFERENCES empresas ON DELETE CASCADE,
            nombre     text NOT NULL,
            UNIQUE (empresa_id, grupo_id),
            UNIQUE (empresa_id, nombre)
        )
    """)
    op.execute("""
        CREATE TABLE equipos (
            equipo_id     uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            empresa_id    uuid NOT NULL REFERENCES empresas ON DELETE CASCADE,
            grupo_id      uuid NOT NULL,
            identificador text NOT NULL,
            nombre        text NOT NULL,
            sistema       text,
            version_sistema text,
            UNIQUE (empresa_id, equipo_id),
            UNIQUE (empresa_id, identificador),
            FOREIGN KEY (empresa_id, grupo_id)
                REFERENCES grupos (empresa_id, grupo_id) ON DELETE CASCADE
        )
    """)
    op.execute("""
        CREATE TABLE programas_instalados (
            programa_id     uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            empresa_id      uuid NOT NULL REFERENCES empresas ON DELETE CASCADE,
            equipo_id       uuid NOT NULL,
            nombre_original text NOT NULL,
            version         text,
            origen          text,
            FOREIGN KEY (empresa_id, equipo_id)
                REFERENCES equipos (empresa_id, equipo_id) ON DELETE CASCADE
        )
    """)
    op.execute("CREATE INDEX ON programas_instalados (empresa_id, equipo_id)")
    op.execute("CREATE INDEX ON equipos (empresa_id, grupo_id)")
    op.execute("""
        CREATE TABLE cola_busquedas (
            busqueda_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            empresa_id  uuid NOT NULL REFERENCES empresas ON DELETE CASCADE,
            consulta    text NOT NULL,
            estado      text NOT NULL DEFAULT 'pendiente'
                        CHECK (estado IN ('pendiente', 'resuelto', 'error')),
            creada      timestamptz NOT NULL DEFAULT now(),
            resuelta    timestamptz
        )
    """)

    for tabla in TABLAS:
        op.execute(f"ALTER TABLE {tabla} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE {tabla} FORCE ROW LEVEL SECURITY")
        op.execute(
            f"CREATE POLICY por_empresa ON {tabla} TO argos_api "
            f"USING (empresa_id = {EMPRESA_ACTUAL}) "
            f"WITH CHECK (empresa_id = {EMPRESA_ACTUAL})"
        )
        op.execute(f"GRANT SELECT, INSERT, UPDATE, DELETE ON {tabla} TO argos_api")

    # La sincronización atiende la cola de todas las empresas, y nada más.
    op.execute("CREATE POLICY sincronizacion_lee ON cola_busquedas FOR SELECT TO argos_sync USING (true)")
    op.execute(
        "CREATE POLICY sincronizacion_resuelve ON cola_busquedas FOR UPDATE TO argos_sync "
        "USING (true) WITH CHECK (true)"
    )
    op.execute("GRANT SELECT ON cola_busquedas TO argos_sync")
    op.execute("GRANT UPDATE (estado, resuelta) ON cola_busquedas TO argos_sync")


def downgrade() -> None:
    for tabla in reversed(TABLAS):
        op.execute(f"DROP TABLE {tabla}")
