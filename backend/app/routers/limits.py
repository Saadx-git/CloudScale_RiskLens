from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from ..db import get_session
from ..deps import owned_portfolio
from ..schemas import LimitIn

router = APIRouter()


async def _limits(session, pid):
    rows = (await session.execute(text("SELECT id, metric, threshold, active FROM alert_limits WHERE portfolio_id = :p ORDER BY metric"),
                                  {"p": pid})).mappings().all()
    events = (await session.execute(text("""SELECT e.value, e.sent_at, l.metric FROM alert_events e
        JOIN alert_limits l ON l.id = e.limit_id WHERE l.portfolio_id = :p ORDER BY e.sent_at DESC LIMIT 20"""),
                                    {"p": pid})).mappings().all()
    return {"limits": [dict(r) for r in rows], "events": [dict(e) for e in events]}


@router.get("/portfolios/{portfolio_id}/limits")
async def get_limits(p: dict = Depends(owned_portfolio), session=Depends(get_session)):
    return await _limits(session, p["id"])


@router.put("/portfolios/{portfolio_id}/limits")
async def put_limits(body: list[LimitIn], p: dict = Depends(owned_portfolio), session: AsyncSession = Depends(get_session)):
    for lim in body:
        await session.execute(text("""INSERT INTO alert_limits (portfolio_id, metric, threshold, active)
            VALUES (:p, :m, :t, :a) ON CONFLICT (portfolio_id, metric)
            DO UPDATE SET threshold = EXCLUDED.threshold, active = EXCLUDED.active,
                updated_at = CASE WHEN (alert_limits.threshold, alert_limits.active) IS DISTINCT FROM (EXCLUDED.threshold, EXCLUDED.active)
                                  THEN now() ELSE alert_limits.updated_at END"""),
                              {"p": p["id"], "m": lim.metric, "t": lim.threshold, "a": lim.active})
    await session.commit()
    return await _limits(session, p["id"])
