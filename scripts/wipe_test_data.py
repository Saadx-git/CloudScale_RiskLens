"""Remove synthetic/test data from the live database (run ON an app instance, e.g. through SSM Run Command):
  cd /opt/risklens && set -a && . /etc/risklens.env && set +a && PYTHONPATH=/opt/risklens:/opt/risklens/vendor python3.12 scripts/wipe_test_data.py
Deletes all price data and derived tables, plus portfolios/jobs/scenarios belonging to @example.invalid test users.
Real users' portfolios are left alone."""
import asyncio

from sqlalchemy import text

from app.db import get_engine

DERIVED = ("alert_events", "ai_reports", "stress_results", "risk_snapshots", "regime_history", "forecasts", "model_evals",
           "ingest_runs", "prices")


async def main() -> None:
    async with get_engine().begin() as c:
        test_users = "(SELECT id FROM users WHERE email LIKE '%@example.invalid')"
        await c.execute(text(f"DELETE FROM portfolios WHERE user_id IN {test_users}"))  # cascades holdings, limits, snapshots
        await c.execute(text(f"DELETE FROM scenarios WHERE user_id IN {test_users}"))
        await c.execute(text(f"DELETE FROM jobs WHERE user_id IN {test_users} OR user_id IS NULL"))
        for t in DERIVED:
            await c.execute(text(f"DELETE FROM {t}"))
        counts = {t: (await c.execute(text(f"SELECT count(*) FROM {t}"))).scalar() for t in ("prices", "portfolios", "risk_snapshots", "jobs")}
    print("after wipe:", counts)


asyncio.run(main())
