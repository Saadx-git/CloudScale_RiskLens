import uuid

from fastapi import APIRouter, Depends, Response
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from ..auth import CurrentUser, current_user
from ..config import get_settings
from ..db import get_session
from ..deps import owned_portfolio
from ..errors import api_error
from ..schemas import HoldingIn, PortfolioIn
from ..services import storage

router = APIRouter()


async def _holdings(session: AsyncSession, pid) -> list[dict]:
    rows = (await session.execute(text("""
        SELECT a.ticker, a.name, a.sector, h.quantity, h.avg_cost FROM holdings h
        JOIN assets a ON a.id = h.asset_id WHERE h.portfolio_id = :p ORDER BY a.ticker"""), {"p": pid})).mappings().all()
    return [dict(r) for r in rows]


@router.get("/portfolios")
async def list_portfolios(user: CurrentUser = Depends(current_user), session: AsyncSession = Depends(get_session)):
    rows = (await session.execute(text("""
        SELECT p.id, p.name, p.created_at,
               (SELECT count(*) FROM holdings h WHERE h.portfolio_id = p.id) AS holdings_count,
               s.market_value, s.var95_1d, s.regime, s.as_of
        FROM portfolios p LEFT JOIN LATERAL (SELECT * FROM risk_snapshots WHERE portfolio_id = p.id
                                             ORDER BY as_of DESC LIMIT 1) s ON TRUE
        WHERE p.user_id = :u ORDER BY p.created_at"""), {"u": user.id})).mappings().all()
    return [dict(r) for r in rows]


@router.post("/portfolios", status_code=201)
async def create_portfolio(body: PortfolioIn, user: CurrentUser = Depends(current_user),
                           session: AsyncSession = Depends(get_session)):
    r = (await session.execute(text("INSERT INTO portfolios (user_id, name) VALUES (:u, :n) RETURNING id, name, created_at"),
                               {"u": user.id, "n": body.name})).mappings().one()
    await session.commit()
    return dict(r)


@router.get("/portfolios/{portfolio_id}")
async def get_portfolio(p: dict = Depends(owned_portfolio), session: AsyncSession = Depends(get_session)):
    return {"id": p["id"], "name": p["name"], "created_at": p["created_at"], "holdings": await _holdings(session, p["id"])}


@router.patch("/portfolios/{portfolio_id}")
async def rename_portfolio(body: PortfolioIn, p: dict = Depends(owned_portfolio),
                           session: AsyncSession = Depends(get_session)):
    await session.execute(text("UPDATE portfolios SET name = :n WHERE id = :p"), {"n": body.name, "p": p["id"]})
    await session.commit()
    return {"id": p["id"], "name": body.name}


@router.delete("/portfolios/{portfolio_id}", status_code=204)
async def delete_portfolio(p: dict = Depends(owned_portfolio), session: AsyncSession = Depends(get_session)):
    await session.execute(text("DELETE FROM portfolios WHERE id = :p"), {"p": p["id"]})
    await session.commit()
    return Response(status_code=204)


@router.put("/portfolios/{portfolio_id}/holdings")
async def replace_holdings(body: list[HoldingIn], p: dict = Depends(owned_portfolio),
                           session: AsyncSession = Depends(get_session)):
    if len(body) > 100:
        raise api_error(422, "too_many_holdings", "At most 100 holdings")
    tickers = [h.ticker.upper() for h in body]
    if len(set(tickers)) != len(tickers):
        raise api_error(422, "duplicate_ticker", "Each ticker may appear once")
    ids = {r.ticker: r.id for r in (await session.execute(
        text("SELECT id, ticker FROM assets WHERE ticker = ANY(:t)"), {"t": tickers})).all()}
    unknown = [t for t in tickers if t not in ids]
    if unknown:
        raise api_error(422, "unknown_ticker", f"Unknown ticker(s): {', '.join(unknown)}")
    await session.execute(text("DELETE FROM holdings WHERE portfolio_id = :p"), {"p": p["id"]})
    for h, t in zip(body, tickers):
        await session.execute(text("INSERT INTO holdings (portfolio_id, asset_id, quantity, avg_cost) VALUES (:p, :a, :q, :c)"),
                              {"p": p["id"], "a": ids[t], "q": h.quantity, "c": h.avg_cost})
    await session.commit()
    return {"holdings": await _holdings(session, p["id"])}


@router.post("/portfolios/{portfolio_id}/uploads")
async def holdings_upload(p: dict = Depends(owned_portfolio), user: CurrentUser = Depends(current_user),
                          session: AsyncSession = Depends(get_session)):
    s = get_settings()
    job_id = (await session.execute(text(
        "INSERT INTO jobs (user_id, portfolio_id, type) VALUES (:u, :p, 'csv_import') RETURNING id"),
        {"u": user.id, "p": p["id"]})).scalar()
    await session.commit()
    key = f"uploads/{user.id}/{p['id']}/{uuid.uuid4()}.csv"
    signed = storage.get_storage().presign_put(s.uploads_bucket, key, "text/csv", {"job-id": str(job_id)}, 300)
    return {"job_id": job_id, "key": key, **signed}
