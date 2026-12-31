from alembic import context

from app.db import USUARIOS, motor

with motor(USUARIOS, "owner").connect() as conexion:
    context.configure(connection=conexion)
    with context.begin_transaction():
        context.run_migrations()
