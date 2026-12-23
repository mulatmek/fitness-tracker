"""Shared live metric semantics and atomic archive/delete function."""
from pathlib import Path
from alembic import op

revision = '0002'
down_revision = '0001'
branch_labels = None
depends_on = None


def upgrade():
    sql = (Path(__file__).parents[1] / 'lifecycle_v1.sql').read_text()
    op.get_bind().exec_driver_sql(sql)


def downgrade():
    op.execute('DROP FUNCTION IF EXISTS fitness.archive_expired(boolean)')
    op.execute('DROP VIEW IF EXISTS fitness.facts')
