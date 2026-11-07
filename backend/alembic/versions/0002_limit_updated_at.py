"""alert_limits.updated_at: a changed limit restarts the 24 h alert de-duplication"""
from alembic import op

revision = "0002"
down_revision = "0001"


def upgrade():
    op.execute("ALTER TABLE alert_limits ADD COLUMN IF NOT EXISTS updated_at TIMESTAMPTZ NOT NULL DEFAULT now()")


def downgrade():
    op.execute("ALTER TABLE alert_limits DROP COLUMN IF EXISTS updated_at")
