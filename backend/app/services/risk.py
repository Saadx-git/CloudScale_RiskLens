"""Loads prices/holdings from Postgres and runs the pure risk engine."""

import asyncio
import json
import time
from pathlib import Path

import pandas as pd
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from risk_engine import Ctx, RiskConfig, compute_risk, load_config, stress

from . import metrics

_CACHE_TTL = 3600
_cache: dict = {"t": 0.0, "val": None}
_cfg: RiskConfig | None = None


def get_cfg() -> RiskConfig:
    global _cfg
    if _cfg is None:
        for p in (Path(__file__).resolve().parents[3] / "config" / "risk.yaml",
                  Path(__file__).resolve().parents[2] / "config" / "risk.yaml"):
            if p.exists():
                _cfg = load_config(str(p))
                break
        else:
            _cfg = RiskConfig()
    return _cfg


def invalidate_cache() -> None:
    _cache.update(t=0.0, val=None)


async def load_matrix(s: AsyncSession) -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    """(prices, suspect, meta) for the whole universe; cached per process for 1 hour."""
    if _cache["val"] is not None and time.time() - _cache["t"] < _CACHE_TTL:
        return _cache["val"]
    rows = (await s.execute(text(
        "SELECT a.ticker, p.date, p.close, p.suspect FROM prices p JOIN assets a ON a.id = p.asset_id"))).all()
    if not rows:
        raise ValueError("no price data loaded")
    df = pd.DataFrame(rows, columns=["ticker", "date", "close", "suspect"])
    df["date"] = pd.to_datetime(df["date"])
    prices = df.pivot(index="date", columns="ticker", values="close").astype(float).sort_index()
    suspect = df.pivot(index="date", columns="ticker", values="suspect").reindex_like(prices).fillna(False).astype(bool)
    meta_rows = (await s.execute(text("SELECT ticker, asset_class, sector FROM assets"))).all()
    meta = {r.ticker: {"asset_class": r.asset_class, "sector": r.sector} for r in meta_rows}
    _cache.update(t=time.time(), val=(prices, suspect, meta))
    return _cache["val"]


async def load_holdings(s: AsyncSession, portfolio_id: str) -> dict:
    rows = (await s.execute(text(
        "SELECT a.ticker, h.quantity FROM holdings h JOIN assets a ON a.id = h.asset_id WHERE h.portfolio_id = :p"),
        {"p": portfolio_id})).all()
    return {r.ticker: float(r.quantity) for r in rows}


async def build_ctx(s: AsyncSession, portfolio_id: str, as_of=None) -> Ctx:
    prices, suspect, meta = await load_matrix(s)
    holdings = await load_holdings(s, portfolio_id)
    if not holdings:
        raise ValueError("portfolio has no holdings")
    as_of = pd.Timestamp(as_of) if as_of else prices.index[-1]
    return await asyncio.to_thread(Ctx, holdings, prices, as_of, get_cfg(), suspect, meta)


async def risk_for_portfolio(s: AsyncSession, portfolio_id: str, as_of=None, save: bool = True) -> dict:
    prices, suspect, meta = await load_matrix(s)
    holdings = await load_holdings(s, portfolio_id)
    if not holdings:
        raise ValueError("portfolio has no holdings")
    as_of_ts = pd.Timestamp(as_of) if as_of else prices.index[-1]
    t0 = time.perf_counter()
    result = await asyncio.to_thread(compute_risk, holdings, prices, as_of_ts, get_cfg(), meta, suspect)
    metrics.put("RiskComputeMs", (time.perf_counter() - t0) * 1000, "Milliseconds")
    if save:
        await save_snapshot(s, portfolio_id, result)
    return result


async def save_snapshot(s: AsyncSession, portfolio_id: str, r: dict) -> None:
    v = r["var"]
    metrics = {"weights": r["allocation"]["ticker"], "sector": r["allocation"]["sector"],
               "asset_class": r["allocation"]["asset_class"], "correlation": r["correlation"],
               "risk_contribution": r["risk_contribution"], "concentration": r["concentration"]}
    await s.execute(text("""
        INSERT INTO risk_snapshots (portfolio_id, as_of, market_value, ann_vol, sharpe, max_drawdown, beta_kse100,
            hhi, var95_1d, var99_1d, es95_1d, regime, metrics)
        VALUES (:p, :d, :mv, :vol, :sh, :mdd, :beta, :hhi, :v95, :v99, :es, :reg, CAST(:m AS jsonb))
        ON CONFLICT (portfolio_id, as_of) DO UPDATE SET market_value = EXCLUDED.market_value,
            ann_vol = EXCLUDED.ann_vol, sharpe = EXCLUDED.sharpe, max_drawdown = EXCLUDED.max_drawdown,
            beta_kse100 = EXCLUDED.beta_kse100, hhi = EXCLUDED.hhi, var95_1d = EXCLUDED.var95_1d,
            var99_1d = EXCLUDED.var99_1d, es95_1d = EXCLUDED.es95_1d, regime = EXCLUDED.regime,
            metrics = EXCLUDED.metrics"""),
        {"p": portfolio_id, "d": pd.Timestamp(r["as_of"]).date(), "mv": r["allocation"]["market_value"],
         "vol": r["ann_vol"], "sh": r["sharpe"], "mdd": r["max_drawdown"], "beta": r["beta_kse100"],
         "hhi": r["concentration"]["hhi"], "v95": v["var95_1d"], "v99": v["var99_1d"], "es": v["es95_1d"],
         "reg": (r.get("regime") or {}).get("regime"), "m": json.dumps(metrics)})
    await s.commit()


async def run_stress(s: AsyncSession, portfolio_id: str, shocks: dict, scenario_id: int | None = None) -> dict:
    ctx = await build_ctx(s, portfolio_id)
    res = await asyncio.to_thread(stress, ctx, shocks)
    if scenario_id is not None:
        await s.execute(text("""INSERT INTO stress_results (portfolio_id, scenario_id, pnl, pnl_pct, by_asset)
                                VALUES (:p, :sc, :pnl, :pct, CAST(:b AS jsonb))"""),
                        {"p": portfolio_id, "sc": scenario_id, "pnl": res["pnl"], "pct": res["pnl_pct"],
                         "b": json.dumps(res["by_asset"])})
        await s.commit()
    return res
