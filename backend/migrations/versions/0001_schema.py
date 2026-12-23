"""Phase 1 relational schema, isolated from Poker Night.

This initial metadata snapshot is frozen in schema_v1.py; later migrations must
use explicit Alembic operations rather than changing the snapshot.
"""
from alembic import op
from pathlib import Path

revision = '0001'
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    sql = (Path(__file__).parents[1] / 'schema_v1.sql').read_text()
    op.get_bind().exec_driver_sql(sql)


def downgrade():
    raise RuntimeError(
        'Use backup recovery for the initial schema; never drop shared infrastructure.')
