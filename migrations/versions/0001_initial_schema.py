"""Safe baseline for the existing SENTINEL database schema.
This migration intentionally makes no schema changes.
Existing tables and data are preserved.
"""
from alembic import op
revision = "0001"
down_revision = None
branch_labels = None
depends_on = None
def upgrade():
    pass
def downgrade():
    pass
