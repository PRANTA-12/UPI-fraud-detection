
"""Create the SENTINEL tables for fresh databases (existing databases are left untouched here; see 0003)."""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade():
    bind = op.get_bind()
    inspector = sa.inspect(bind)

    # Existing database: preserve its current schema.
    if inspector.has_table("transactions"):
        return

    op.create_table(
        "transactions",
        sa.Column("transaction_id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("transaction_time", sa.Float()),
        sa.Column("amount", sa.Numeric(12, 2)),
        *[sa.Column(f"v{i}", sa.Float()) for i in range(1, 29)],
        sa.Column("actual_class", sa.Integer()),
    )

    op.create_table(
        "users",
        sa.Column("user_id", sa.BigInteger(), sa.Identity(), primary_key=True),
        sa.Column("username", sa.String(64), nullable=False, unique=True),
        sa.Column("password_hash", sa.String(255), nullable=False),
        sa.Column("role", sa.String(20), nullable=False, server_default="viewer"),
        sa.Column("active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("last_login_at", sa.DateTime(timezone=True)),
        sa.CheckConstraint("role IN ('viewer', 'analyst', 'admin')", name="ck_users_role"),
    )

    op.create_table(
        "app_settings",
        sa.Column("key", sa.String(100), primary_key=True),
        sa.Column("value", postgresql.JSONB(), nullable=False),
        sa.Column("updated_by", sa.String(64)),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )

    op.create_table(
        "audit_log",
        sa.Column("audit_id", sa.BigInteger(), sa.Identity(), primary_key=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("username", sa.String(64)),
        sa.Column("action", sa.String(100), nullable=False),
        sa.Column("ip", sa.String(64)),
        sa.Column("detail", postgresql.JSONB(), nullable=False, server_default=sa.text("'{}'::jsonb")),
    )
    op.create_index("ix_audit_created_at", "audit_log", ["created_at"])

    op.create_table(
        "fraud_predictions",
        sa.Column("prediction_id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("transaction_id", sa.Integer(), sa.ForeignKey("transactions.transaction_id")),
        sa.Column("fraud_probability", sa.Float()),
        sa.Column("predicted_class", sa.Integer()),
        sa.Column("model_name", sa.String(50)),
        sa.Column("threshold", sa.Float()),
        sa.Column("prediction_time", sa.DateTime(), server_default=sa.func.current_timestamp()),
        sa.Column("model_version", sa.String(100)),
        sa.Column("risk_level", sa.String(30)),
        sa.Column("source", sa.String(50)),
        sa.Column("status", sa.String(30), nullable=False, server_default="completed"),
        sa.Column("idempotency_key", sa.Text()),
        sa.Column("enqueued_at", sa.DateTime(timezone=True)),
        sa.Column("processed_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("inference_ms", sa.Float()),
        sa.Column("latency_ms", sa.Float()),
    )

    op.create_index(
        "uq_fraud_predictions_idempotency",
        "fraud_predictions",
        ["idempotency_key"],
        unique=True,
        postgresql_where=sa.text("idempotency_key IS NOT NULL"),
    )

    op.execute("""
        CREATE VIEW latest_predictions AS
        SELECT DISTINCT ON (transaction_id)
            prediction_id,
            transaction_id,
            fraud_probability,
            predicted_class,
            model_name,
            threshold,
            prediction_time,
            model_version,
            risk_level,
            source,
            status,
            idempotency_key,
            enqueued_at,
            processed_at,
            inference_ms,
            latency_ms
        FROM fraud_predictions
        ORDER BY transaction_id, processed_at DESC, prediction_id DESC
    """)


def downgrade():
    """Non-destructive: drops only derived objects. Tables and their rows are NEVER dropped by a downgrade."""
    op.execute("DROP VIEW IF EXISTS latest_predictions")
    op.execute("DROP INDEX IF EXISTS uq_fraud_predictions_idempotency")
    op.execute("DROP INDEX IF EXISTS ix_audit_created_at")
