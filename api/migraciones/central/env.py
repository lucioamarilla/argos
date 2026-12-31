from alembic import context

from app.db import CENTRAL, motor

with motor(CENTRAL, "owner").connect() as conexion:
    context.configure(connection=conexion)
    with context.begin_transaction():
        context.run_migrations()
