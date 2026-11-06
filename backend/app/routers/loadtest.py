import asyncio
import hmac

from fastapi import APIRouter, Depends, Header
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from risk_engine import Ctx, compute_risk, stress

from ..config import get_settings
from ..db import get_session
from ..errors import api_error
from ..services import risk as svc

router = APIRouter()


def _burn(prices, suspect, meta, cfg, presets):
    equities = sorted(t for t, m in meta.items() if m["asset_class"] == "equity" and t in prices.columns)
    holdings = {t: 100 for t in equities}
    as_of = prices.index[-1]
    compute_risk(holdings, prices, as_of, cfg, meta, suspect)
    ctx = Ctx(holdings, prices, as_of, cfg, suspect, meta)
    for shocks in presets:
        stress(ctx, shocks)


@router.post("/loadtest/burn")
async def burn(x_loadtest_key: str | None = Header(default=None), session: AsyncSession = Depends(get_session)):
    key = get_settings().loadtest_key
    if not key or not x_loadtest_key or not hmac.compare_digest(x_loadtest_key, key):
        raise api_error(403, "forbidden", "Bad load-test key")
    prices, suspect, meta = await svc.load_matrix(session)
    presets = [r[0] for r in (await session.execute(text("SELECT shocks FROM scenarios WHERE source = 'preset'"))).all()]
    await asyncio.to_thread(_burn, prices, suspect, meta, svc.get_cfg(), presets)
    return {"status": "done", "scenarios": len(presets)}
