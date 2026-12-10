"""Baseline marker for the original (pre-SENTINEL) database.

Intentionally makes no schema changes: the original `transactions` / `fraud_predictions` tables and their
data are preserved. Fresh databases get their tables from 0002; everything else is reconciled by 0003.
"""
revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    pass


def downgrade():
    pass
