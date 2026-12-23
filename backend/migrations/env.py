from alembic import context
from app.core.database import Base, engine
from app import models  # noqa: F401
from migrations.schema_filter import include_schema


def run():
    with engine.begin() as connection:
        connection.exec_driver_sql('SELECT pg_advisory_xact_lock(794102337)')
        # Keep reflected foreign keys and the version table schema-qualified,
        # including when the database role is also named "fitness". This changes
        # only this migration transaction, never another application's session.
        connection.exec_driver_sql('SET LOCAL search_path TO public')
        connection.dialect.default_schema_name = 'public'
        connection.exec_driver_sql('CREATE SCHEMA IF NOT EXISTS fitness')
        context.configure(connection=connection,
                          target_metadata=Base.metadata,
                          version_table_schema='fitness',
                          include_schemas=True,
                          include_name=lambda name, kind, parents: include_schema(
                              name, kind, connection.dialect.default_schema_name))
        with context.begin_transaction():
            context.run_migrations()


run()
