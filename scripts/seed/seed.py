"""Seed assets and preset scenarios (idempotent). Usage: python scripts/seed/seed.py
Reads DB settings from the same env vars as the backend."""

import asyncio
import csv
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent.parent / "backend"))

from sqlalchemy import text  # noqa: E402

from app.db import get_engine  # noqa: E402


async def seed() -> None:
    assets = list(csv.DictReader((HERE / "assets.csv").open()))
    presets = json.loads((HERE / "scenarios.json").read_text())
    async with get_engine().begin() as conn:
        for a in assets:
            await conn.execute(
                text("""INSERT INTO assets (ticker, name, asset_class, sector, psx_sector_code)
                        VALUES (:ticker, :name, :asset_class, :sector, :code)
                        ON CONFLICT (ticker) DO UPDATE SET name = EXCLUDED.name,
                        asset_class = EXCLUDED.asset_class, sector = EXCLUDED.sector,
                        psx_sector_code = EXCLUDED.psx_sector_code"""),
                {**a, "code": a["psx_sector_code"] or None},
            )
        for p in presets:
            exists = (await conn.execute(
                text("SELECT 1 FROM scenarios WHERE user_id IS NULL AND source = 'preset' AND name = :n"),
                {"n": p["name"]})).first()
            if not exists:
                await conn.execute(
                    text("INSERT INTO scenarios (name, shocks, source) VALUES (:n, CAST(:s AS jsonb), 'preset')"),
                    {"n": p["name"], "s": json.dumps(p["shocks"])})
    print(f"seeded {len(assets)} assets, {len(presets)} presets")


if __name__ == "__main__":
    asyncio.run(seed())
