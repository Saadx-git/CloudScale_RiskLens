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
