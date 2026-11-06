"""initial schema (spec section 7)"""
import re
from pathlib import Path

from alembic import op

revision = "0001"
down_revision = None

SCHEMA = Path(__file__).resolve().parents[2] / "app" / "schema.sql"


def upgrade():
    # Concurrent instances are serialized by the advisory lock taken in the launch-template user data.
    # strip "-- ..." comments first: they contain ":" JSON that SQLAlchemy would read as bind params
    sql = re.sub(r"--[^\n]*", "", SCHEMA.read_text())
    for stmt in sql.split(";"):
        if stmt.strip():
            op.execute(stmt)


def downgrade():
    for t in ("ai_reports", "jobs", "alert_events", "alert_limits", "regime_history", "model_evals", "forecasts",
              "stress_results", "scenarios", "risk_snapshots", "holdings", "portfolios", "ingest_runs", "prices",
              "assets", "users"):
        op.execute(f"DROP TABLE IF EXISTS {t} CASCADE")
