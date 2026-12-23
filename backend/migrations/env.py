from alembic import context
from app.core.database import Base, engine
from app import models  # noqa: F401


def run():
    with engine.begin() as connection:
        connection.exec_driver_sql('SELECT pg_advisory_xact_lock(794102337)')
        connection.exec_driver_sql('CREATE SCHEMA IF NOT EXISTS fitness')
        context.configure(
            connection=connection,
            target_metadata=Base.metadata,
            version_table_schema='fitness',
            include_schemas=True,
            include_name=lambda name, kind, parents: kind != 'schema' or name == 'fitness')
        with context.begin_transaction():
            context.run_migrations()


run()
