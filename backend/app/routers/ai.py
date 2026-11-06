import asyncio
import json

from fastapi import APIRouter, Depends
from pydantic import ValidationError
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from ..auth import CurrentUser, current_user
from ..db import get_session
from ..deps import owned_portfolio
from ..errors import api_error
from ..schemas import WhatIfIn, WhatIfOut
from ..services import bedrock, metrics
from ..services import risk as svc

router = APIRouter()
DAILY_LIMIT = 20


async def _check_daily_limit(session: AsyncSession, user_id: str) -> None:
    n = (await session.execute(text("""
        SELECT (SELECT count(*) FROM ai_reports a JOIN risk_snapshots s ON s.id = a.snapshot_id
                JOIN portfolios p ON p.id = s.portfolio_id WHERE p.user_id = :u AND a.created_at > now() - interval '1 day')
             + (SELECT count(*) FROM scenarios WHERE user_id = :u AND source = 'ai' AND created_at > now() - interval '1 day')"""),
        {"u": user_id})).scalar()
    if n >= DAILY_LIMIT:
        raise api_error(429, "ai_limit", f"Daily AI limit of {DAILY_LIMIT} requests reached")


@router.post("/portfolios/{portfolio_id}/whatif")
async def whatif(body: WhatIfIn, p: dict = Depends(owned_portfolio), user: CurrentUser = Depends(current_user),
                 session: AsyncSession = Depends(get_session)):
    await _check_daily_limit(session, user.id)
    try:
        raw = await asyncio.to_thread(bedrock.get_bedrock().interpret_scenario, body.prompt)
        parsed = WhatIfOut(**raw)
    except bedrock.BedrockError as e:
        raise api_error(503, "ai_unavailable", "The AI model is not available right now. Try again shortly.") from e
    except (ValidationError, TypeError) as e:
        raise api_error(422, "ai_unparseable", "Could not interpret scenario") from e
    shocks = parsed.model_dump(include={"kse100_pct", "usdpkr_pct", "gold_pct", "rate_bps", "sector_pct"})
    sid = (await session.execute(text("""INSERT INTO scenarios (user_id, name, shocks, source, prompt)
        VALUES (:u, :n, CAST(:s AS jsonb), 'ai', :p) RETURNING id"""),
        {"u": user.id, "n": parsed.scenario_name, "s": json.dumps(shocks), "p": body.prompt})).scalar()
    await session.commit()
    try:
        result = await svc.run_stress(session, p["id"], shocks, sid)
    except ValueError as e:
        raise api_error(422, "insufficient_data", str(e)) from e
    return {"scenario_id": sid, "name": parsed.scenario_name, "shocks": shocks, "assumptions": parsed.assumptions,
            "unsupported": parsed.unsupported, "result": result}


@router.post("/portfolios/{portfolio_id}/narrative")
async def narrative(p: dict = Depends(owned_portfolio), user: CurrentUser = Depends(current_user),
                    session: AsyncSession = Depends(get_session)):
    try:
        await svc.risk_for_portfolio(session, p["id"])  # makes sure today's snapshot exists
    except ValueError as e:
        raise api_error(422, "insufficient_data", str(e)) from e
    snap = (await session.execute(text("SELECT * FROM risk_snapshots WHERE portfolio_id = :p ORDER BY as_of DESC LIMIT 1"),
                                  {"p": p["id"]})).mappings().one()
    cached = (await session.execute(text("SELECT narrative, created_at FROM ai_reports WHERE snapshot_id = :s ORDER BY id DESC LIMIT 1"),
                                    {"s": snap["id"]})).mappings().first()
    if cached:
        return {"narrative": cached["narrative"], "cached": True, "as_of": snap["as_of"]}
    await _check_daily_limit(session, user.id)
    m = snap["metrics"]
    rc = sorted(m["risk_contribution"].items(), key=lambda kv: -kv[1]["risk_share"])[:5]
    stresses = (await session.execute(text("""SELECT sc.name, sr.pnl, sr.pnl_pct FROM stress_results sr
        JOIN scenarios sc ON sc.id = sr.scenario_id WHERE sr.portfolio_id = :p ORDER BY sr.run_at DESC LIMIT 5"""),
                                      {"p": p["id"]})).mappings().all()
    forecasts = (await session.execute(text("""SELECT a.ticker, f.p10, f.p50, f.p90 FROM holdings h
        JOIN assets a ON a.id = h.asset_id JOIN LATERAL (SELECT * FROM forecasts WHERE asset_id = a.id AND horizon_days = 21
        ORDER BY as_of DESC LIMIT 1) f ON TRUE WHERE h.portfolio_id = :p"""), {"p": p["id"]})).mappings().all()
    summary = {"market_value": snap["market_value"], "ann_vol": snap["ann_vol"], "sharpe": snap["sharpe"],
               "beta_kse100": snap["beta_kse100"], "max_drawdown": snap["max_drawdown"], "var95_1d": snap["var95_1d"],
               "es95_1d": snap["es95_1d"], "mc_var95_21d": snap["mc_var95_21d"], "regime": snap["regime"],
               "top_risk_contributors": [{"ticker": t, **v} for t, v in rc], "sector_weights": m["sector"],
               "recent_stress_results": [dict(s) for s in stresses], "forecast_21d": [dict(f) for f in forecasts]}
    try:
        text_out, tin, tout = await asyncio.to_thread(bedrock.get_bedrock().narrate, json.loads(json.dumps(summary, default=float)))
    except bedrock.BedrockError as e:
        raise api_error(503, "ai_unavailable", "The AI model is not available right now. Try again shortly.") from e
    metrics.put("BedrockInputTokens", tin, "Count")
    metrics.put("BedrockOutputTokens", tout, "Count")
    await session.execute(text("""INSERT INTO ai_reports (snapshot_id, model_id, narrative, input_tokens, output_tokens)
        VALUES (:s, :m, :n, :i, :o)"""), {"s": snap["id"], "m": "bedrock", "n": text_out, "i": tin, "o": tout})
    await session.commit()
    return {"narrative": text_out, "cached": False, "as_of": snap["as_of"]}
