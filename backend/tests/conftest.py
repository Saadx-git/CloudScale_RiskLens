import os
import re
from pathlib import Path

os.environ.update(DB_HOST="localhost", DB_PORT="5433", DB_NAME="risklens_test", DB_PASSWORD="localdev",
                  DEV_AUTH="1", USE_FAKES="1", LOADTEST_KEY="k", UPLOADS_BUCKET="up", DATA_BUCKET="data",
                  REPORTS_BUCKET="rep")

import numpy as np
import pandas as pd
import pytest
import pytest_asyncio
from app.db import get_engine
from app.main import app
from app.services import risk as risk_svc
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text

ROOT = Path(__file__).resolve().parents[2]
STOCKS = ["HBL", "MCB", "MEBL", "OGDC", "PPL", "PSO", "FFC", "EFERT", "LUCK", "DGKC", "HUBC", "SYS", "INDU",
          "SEARL", "ENGROH"]


def synthetic_prices(days: int = 800, seed: int = 0) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    idx = pd.bdate_range(end="2026-11-05", periods=days)
    kse = rng.normal(0.0004, 0.01, days)
    cols = {"KSE100": 45000 * np.exp(np.cumsum(kse))}
    for i, t in enumerate(STOCKS):
        r = (0.6 + 0.05 * i) * kse + rng.normal(0.0003, 0.012, days)
        cols[t] = (50 + 10 * i) * np.exp(np.cumsum(r))
    cols["GOLD"] = 500000 * np.exp(np.cumsum(rng.normal(0.0003, 0.008, days)))
    cols["USDPKR"] = 280 * np.exp(np.cumsum(rng.normal(0.0001, 0.002, days)))
    cols["TBILL"] = np.full(days, 100.0)
    return pd.DataFrame(cols, index=idx)


@pytest_asyncio.fixture(scope="session", autouse=True)
async def database():
    eng = get_engine()
    schema = re.sub(r"--[^\n]*", "", (ROOT / "backend/app/schema.sql").read_text())
    async with eng.begin() as c:
        await c.execute(text("DROP SCHEMA public CASCADE"))
        await c.execute(text("CREATE SCHEMA public"))
        for stmt in schema.split(";"):
            if stmt.strip():
                await c.execute(text(stmt))
    from scripts.seed.seed import seed

    await seed()
    prices = synthetic_prices()
    async with eng.begin() as c:
        ids = {r.ticker: r.id for r in (await c.execute(text("SELECT id, ticker FROM assets"))).all()}
        rows = [{"a": ids[t], "d": d.date(), "c": float(v)} for t in prices.columns for d, v in prices[t].items()]
        await c.execute(text("INSERT INTO prices (asset_id, date, close, source) VALUES (:a, :d, :c, 'backfill')"), rows)
    risk_svc.invalidate_cache()
    yield


@pytest_asyncio.fixture
async def client():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://t") as c:
        yield c


def auth(sub="user1", admin=False):
    return {"Authorization": f"Bearer dev:{sub}:{sub}@example.com" + (":admin" if admin else "")}


@pytest.fixture
def h1():
    return auth("user1")
