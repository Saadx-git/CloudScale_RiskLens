"""Forecast helpers (C1-C4): features from ml/features.py, endpoint call, P10/P50/P90 bands, portfolio fan."""
import asyncio
import json
from math import sqrt
from pathlib import Path

import numpy as np
import pandas as pd
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from risk_engine import Ctx, volatility

from . import risk as risk_svc
from .sagemaker import SageMakerError, get_sagemaker


def get_features():
    try:
        from ml import features  # bundled into the release zip; the repo root is on the path in dev
    except ImportError as e:
        raise SageMakerError(f"ml.features not available: {e}") from e
    return features


def _meta_path() -> Path:
    return Path(get_features().__file__).parent / "artifacts" / "forecast_meta.json"


def load_meta() -> dict:
    try:
        return json.loads(_meta_path().read_text())
    except OSError as e:
        raise SageMakerError(f"forecast_meta.json missing: {e}") from e


def z_value(meta: dict, name: str, h: int) -> float:
    """z10 / z90 for horizon h; accepts {z10: {5: x}} or {bands: {5: {z10: x}}}."""
    try:
        return float(meta[name][str(h)])
    except (KeyError, TypeError):
        return float(meta["bands"][str(h)][name])


def validation_period(meta: dict) -> tuple[pd.Timestamp, pd.Timestamp]:
    v = meta.get("validation") or meta
    return pd.Timestamp(v.get("start") or v["validation_start"]), pd.Timestamp(v.get("end") or v["validation_end"])


async def load_volume(s: AsyncSession) -> pd.DataFrame:
    rows = (await s.execute(text("SELECT a.ticker, p.date, p.volume FROM prices p JOIN assets a ON a.id = p.asset_id "
                                 "WHERE p.volume IS NOT NULL"))).all()
    if not rows:
        return pd.DataFrame()
    df = pd.DataFrame(rows, columns=["ticker", "date", "volume"])
    df["date"] = pd.to_datetime(df["date"])
    return df.pivot(index="date", columns="ticker", values="volume").astype(float).sort_index()


def predict(prices: pd.DataFrame, as_of, meta: dict, volume=None, client=None) -> pd.DataFrame:
    """One endpoint call for all (series, horizon) rows -> DataFrame[r, close, p10, p50, p90]."""
    f = get_features()
    rows = f.inference_rows(prices, as_of, volume if volume is not None and len(volume) else None)
    r = (client or get_sagemaker()).invoke(f.to_csv_lines(rows))
    if len(r) != len(rows):
        raise SageMakerError(f"expected {len(rows)} predictions, got {len(r)}")
    h = rows.index.get_level_values("horizon").to_numpy()
    out = pd.DataFrame({"r": np.asarray(r, dtype=float), "close": rows["close"].to_numpy()}, index=rows.index)
    sd = rows["vol_21"].to_numpy() * np.sqrt(h / 252)
    for q in ("10", "90"):
        z = np.array([z_value(meta, "z" + q, int(x)) for x in h])
        out["p" + q] = out["close"] * np.exp(out["r"] + z * sd)
    out["p50"] = out["close"] * np.exp(out["r"])
    return out


def _rows(df: pd.DataFrame, h: int) -> dict:
    return {s: {k: float(v) for k, v in row.items()} for s, row in df.xs(h, level="horizon")[["close", "p10", "p50", "p90"]].iterrows()}


async def stored_forecasts(s: AsyncSession, tickers: list[str]) -> tuple[pd.Timestamp | None, dict]:
    """Latest as_of (for these tickers) -> {(ticker, h): (p10, p50, p90)}."""
    rows = (await s.execute(text("""SELECT a.ticker, f.horizon_days, f.p10, f.p50, f.p90, f.as_of FROM forecasts f
        JOIN assets a ON a.id = f.asset_id WHERE a.ticker = ANY(:t) AND f.as_of = (SELECT max(as_of) FROM forecasts)
        ORDER BY f.created_at"""), {"t": tickers})).all()
    if not rows:
        return None, {}
    return pd.Timestamp(rows[0].as_of), {(r.ticker, r.horizon_days): tuple(float(x) for x in (r.p10, r.p50, r.p90)) for r in rows}


async def portfolio_forecast(s: AsyncSession, portfolio_id: str) -> dict:
    """Per-holding bands for both horizons + the C2 fan approximation."""
    prices, _, _ = await risk_svc.load_matrix(s)
    holdings = await risk_svc.load_holdings(s, portfolio_id)
    if not holdings:
        raise ValueError("portfolio has no holdings")
    tickers = list(holdings)
    as_of, stored = await stored_forecasts(s, tickers)
    if as_of is None or as_of < prices.index[-1]:  # stale or missing: live call, fall back to stored if it fails
        try:
            meta = load_meta()
            df = await asyncio.to_thread(predict, prices, prices.index[-1], meta, await load_volume(s))
            as_of = prices.index[-1]
            stored = {(t, h): tuple(df.loc[(t, h), ["p10", "p50", "p90"]]) for t, h in df.index if t in holdings}
        except SageMakerError:
            if as_of is None:
                raise
    meta = None
    ctx = Ctx(holdings, prices, as_of, risk_svc.get_cfg(), meta=None)
    sigma = await asyncio.to_thread(volatility, ctx)  # annualised portfolio vol from the risk engine
    out = {}
    for h in (5, 21):
        rows, med = [], 0.0
        for t, q in holdings.items():
            last = float(ctx.px.iloc[-1][t])
            band = stored.get((t, h))
            if band is None:  # not forecast (e.g. TBILL): flat
                med += q * last
                continue
            rows.append({"ticker": t, "last": last, "p10": band[0], "p50": band[1], "p90": band[2]})
            med += q * band[1]
        try:
            meta = meta or load_meta()
            sd = ctx.V * sigma * sqrt(h / 252)
            fan = {"today": ctx.V, "p50": med, "p10": med + z_value(meta, "z10", h) * sd, "p90": med + z_value(meta, "z90", h) * sd}
        except SageMakerError:
            fan = None
        out[h] = {"holdings": rows, "fan": fan}
    return {"as_of": str(as_of.date()), "horizons": out,
            "fan_note": "Approximation: median = sum of quantity x P50; band from portfolio volatility scaled by validation z-percentiles."}


async def backtest(s: AsyncSession, series: str, date) -> dict:
    meta = load_meta()
    start, end = validation_period(meta)
    d = pd.Timestamp(date)
    if not start <= d <= end:
        raise ValueError(f"date must be inside the validation period {start.date()} to {end.date()}")
    prices, _, _ = await risk_svc.load_matrix(s)
    if series not in prices.columns:
        raise KeyError(series)
    past = prices.loc[:d]
    if past.empty:
        raise ValueError("no prices on or before that date")
    as_of = past.index[-1]
    df = await asyncio.to_thread(predict, prices.loc[:as_of], as_of, meta, await load_volume(s))
    col, pos = prices[series].dropna(), None
    pos = col.index.get_loc(as_of) if as_of in col.index else None
    res = {}
    for h in (5, 21):
        row = df.loc[(series, h)]
        realized = float(col.iloc[pos + h]) if pos is not None and pos + h < len(col) else None
        res[h] = {"p10": float(row.p10), "p50": float(row.p50), "p90": float(row.p90), "last": float(row.close), "realized": realized}
    return {"series": series, "as_of": str(as_of.date()), "forecasts": res}


async def evaluation(s: AsyncSession) -> dict | None:
    row = (await s.execute(text("SELECT model_version, metrics FROM model_evals ORDER BY created_at DESC LIMIT 1"))).mappings().first()
    if row:
        out = dict(row)
    else:
        p = _meta_path().parent / "eval.json"
        if not p.exists():
            return None
        ev = json.loads(p.read_text())
        out = {"model_version": ev.get("model_version"), "metrics": ev}
    try:
        out["validation"] = dict(zip(("start", "end"), (str(x.date()) for x in validation_period(load_meta()))))
    except (SageMakerError, KeyError):
        out["validation"] = None
    return out
