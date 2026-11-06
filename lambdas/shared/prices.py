"""Sync (pg8000) loaders that feed the pure risk engine from RDS."""
import numpy as np
import pandas as pd

from shared import db


def _date_index(dates) -> pd.DatetimeIndex:
    """DatetimeIndex built from epoch nanoseconds. pd.to_datetime on python date objects crashes (SIGSEGV) in the arm64
    AWS SDK for pandas layer, so no unit conversion is left for pandas to do."""
    ns = np.array([d.toordinal() - 719163 for d in dates], dtype="int64") * 86_400_000_000_000
    return pd.DatetimeIndex(ns.view("datetime64[ns]"))


def load_matrix(conn) -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    rows = db.rows(conn, "SELECT a.ticker, p.date, p.close, p.suspect FROM prices p JOIN assets a ON a.id = p.asset_id")
    if not rows:
        raise ValueError("no price data loaded")
    df = pd.DataFrame(rows)
    df["close"] = df["close"].astype(float)
    days = sorted({r["date"] for r in rows})
    df["day"] = df["date"].map({d: i for i, d in enumerate(days)}).astype("int64")  # integer position, converted below
    prices = df.pivot(index="day", columns="ticker", values="close").sort_index()
    suspect = df.pivot(index="day", columns="ticker", values="suspect").reindex_like(prices).fillna(False).astype(bool)
    prices.index = suspect.index = _date_index(days)
    meta = {r["ticker"]: {"asset_class": r["asset_class"], "sector": r["sector"]}
            for r in db.rows(conn, "SELECT ticker, asset_class, sector FROM assets")}
    return prices, suspect, meta


def load_holdings(conn, portfolio_id) -> dict:
    return {r["ticker"]: float(r["quantity"]) for r in db.rows(
        conn, "SELECT a.ticker, h.quantity FROM holdings h JOIN assets a ON a.id = h.asset_id WHERE h.portfolio_id = :p",
        p=portfolio_id)}
