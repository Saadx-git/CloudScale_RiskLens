import asyncio

from fastapi import APIRouter, Depends, Query
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from risk_engine import var_backtest, var_history

from ..db import get_session
from ..deps import owned_portfolio
from ..errors import api_error
from ..schemas import StressIn
from ..services import risk as svc

router = APIRouter()


def _bad_data(e: ValueError):
    return api_error(422, "insufficient_data", str(e))


@router.get("/portfolios/{portfolio_id}/risk")
async def risk(as_of: str | None = Query(default=None), p: dict = Depends(owned_portfolio),
               session: AsyncSession = Depends(get_session)):
    try:
        return await svc.risk_for_portfolio(session, p["id"], as_of, save=as_of is None)
    except ValueError as e:
        raise _bad_data(e) from e


@router.get("/portfolios/{portfolio_id}/risk/history")
async def risk_history(p: dict = Depends(owned_portfolio), session: AsyncSession = Depends(get_session)):
    rows = (await session.execute(text("""
        SELECT as_of, market_value, var95_1d, var99_1d, es95_1d, ann_vol, regime
        FROM risk_snapshots WHERE portfolio_id = :p ORDER BY as_of"""), {"p": p["id"]})).mappings().all()
    snaps = [dict(r) | {"modeled": False} for r in rows]
    # a new portfolio has few nightly snapshots: fill the year before them from price history at today's holdings
    try:
        ctx = await svc.build_ctx(session, p["id"])
        modeled = await asyncio.to_thread(var_history, ctx)
    except ValueError:
        return snaps
    first = str(snaps[0]["as_of"]) if snaps else "9999-12-31"
    return [m | {"modeled": True} for m in modeled if m["as_of"] < first] + snaps


@router.get("/portfolios/{portfolio_id}/var-backtest")
async def backtest(p: dict = Depends(owned_portfolio), session: AsyncSession = Depends(get_session)):
    try:
        ctx = await svc.build_ctx(session, p["id"])
        return await asyncio.to_thread(var_backtest, ctx)
    except ValueError as e:
        raise _bad_data(e) from e


@router.post("/portfolios/{portfolio_id}/stress")
async def stress(body: StressIn, p: dict = Depends(owned_portfolio), session: AsyncSession = Depends(get_session)):
    if (body.scenario_id is None) == (body.shocks is None):
        raise api_error(422, "validation_error", "Provide exactly one of scenario_id or shocks")
    scenario_id, name = None, "Custom shocks"
    if body.scenario_id is not None:
        row = (await session.execute(text("""SELECT id, name, shocks FROM scenarios WHERE id = :s
            AND (user_id IS NULL OR user_id = :u)"""), {"s": body.scenario_id, "u": p["user_id"]})).mappings().first()
        if row is None:
            raise api_error(404, "not_found", "Scenario not found")
        shocks, scenario_id, name = row["shocks"], row["id"], row["name"]
    else:
        shocks = body.shocks.model_dump()
    try:
        res = await svc.run_stress(session, p["id"], shocks, scenario_id)
    except ValueError as e:
        raise _bad_data(e) from e
    return {"scenario": name, "scenario_id": scenario_id, "shocks": shocks, **res}
