def include_schema(name, kind, default_schema):
    """Alembic represents the connection's default schema with None."""
    return (kind != 'schema' or name == 'fitness' or (name is None and default_schema == 'fitness'))
