"""Sync (pg8000) loaders that feed the pure risk engine from RDS."""
import pandas as pd

from shared import db


def load_matrix(conn) -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    rows = db.rows(conn, "SELECT a.ticker, p.date, p.close, p.suspect FROM prices p JOIN assets a ON a.id = p.asset_id")
    if not rows:
        raise ValueError("no price data loaded")
    df = pd.DataFrame(rows)
    df["date"] = pd.to_datetime(df["date"])
    df["close"] = df["close"].astype(float)
    prices = df.pivot(index="date", columns="ticker", values="close").sort_index()
    suspect = df.pivot(index="date", columns="ticker", values="suspect").reindex_like(prices).fillna(False).astype(bool)
    meta = {r["ticker"]: {"asset_class": r["asset_class"], "sector": r["sector"]}
            for r in db.rows(conn, "SELECT ticker, asset_class, sector FROM assets")}
    return prices, suspect, meta


def load_holdings(conn, portfolio_id) -> dict:
    return {r["ticker"]: float(r["quantity"]) for r in db.rows(
        conn, "SELECT a.ticker, h.quantity FROM holdings h JOIN assets a ON a.id = h.asset_id WHERE h.portfolio_id = :p",
        p=portfolio_id)}
