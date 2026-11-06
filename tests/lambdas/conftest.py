import csv
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def conn(monkeypatch):
    for k, v in dict(DB_HOST="localhost", DB_PORT="5433", DB_NAME="risklens_lambda", DB_PASSWORD="localdev").items():
        monkeypatch.setenv(k, v)
    from shared import db

    c = db.connect()
    c.run("DROP SCHEMA public CASCADE")
    c.run("CREATE SCHEMA public")
    for stmt in re.sub(r"--[^\n]*", "", (ROOT / "backend/app/schema.sql").read_text()).split(";"):
        if stmt.strip():
            c.run(stmt)
    for a in csv.DictReader((ROOT / "scripts/seed/assets.csv").open()):
        c.run("INSERT INTO assets (ticker, name, asset_class, sector) VALUES (:t, :n, :c, :s)",
              t=a["ticker"], n=a["name"], c=a["asset_class"], s=a["sector"])
    yield c
    c.close()


@pytest.fixture
def loaded(conn):
    """conn + 800 days of synthetic prices, one user, one portfolio with 4 holdings."""
    from synthetic import synthetic_prices

    prices = synthetic_prices()
    ids = {t: i for i, t in conn.run("SELECT id, ticker FROM assets")}
    a, d, c = [], [], []
    for t in prices.columns:
        for day, v in prices[t].items():
            a.append(ids[t]); d.append(day.date()); c.append(float(v))  # noqa: E702
    conn.run("""INSERT INTO prices (asset_id, date, close, source)
                SELECT x, y, z, 'backfill' FROM unnest(CAST(:a AS int[]), CAST(:d AS date[]), CAST(:c AS numeric[])) AS t(x, y, z)""",
             a=a, d=d, c=c)
    uid = conn.run("INSERT INTO users (cognito_sub, email) VALUES ('s', 'e') RETURNING id")[0][0]
    pid = conn.run("INSERT INTO portfolios (user_id, name) VALUES (:u, 'p') RETURNING id", u=uid)[0][0]
    for t in ("HBL", "OGDC", "LUCK", "GOLD"):
        conn.run("INSERT INTO holdings (portfolio_id, asset_id, quantity) VALUES (:p, :a, 100)", p=pid, a=ids[t])
    conn.uid, conn.pid = uid, pid
    return conn
