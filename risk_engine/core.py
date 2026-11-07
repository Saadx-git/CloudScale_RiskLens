"""Pure risk calculations (numpy + pandas only). Every entry point is bound to an `as_of` date and
never reads prices after it, which is what makes backtesting (C4, C5) valid."""

from math import erfc, log, sqrt

import numpy as np
import pandas as pd

from .config import RiskConfig

TRADING_DAYS = 252
KSE = "KSE100"
CHI2_95_DF1 = 3.841458820694124
MAX_FFILL = 5  # rows a missing price is carried forward (suspended symbols, holidays); longer holes stay NaN
MAX_GAP_DAYS = 10  # a return spanning a longer hole in the data (missing weeks) is not a daily return


def _upto(df: pd.DataFrame, as_of) -> pd.DataFrame:
    return df.loc[: pd.Timestamp(as_of)]


def log_returns(prices: pd.DataFrame, as_of, suspect: pd.DataFrame | None = None) -> pd.DataFrame:
    """Daily log returns up to as_of. Gaps are forward-filled; suspect days are set to NaN."""
    p = _upto(prices, as_of).ffill(limit=MAX_FFILL)
    r = np.log(p).diff().iloc[1:]
    gap = (p.index.to_series().diff().dt.days > MAX_GAP_DAYS).iloc[1:].to_numpy()
    if gap.any():
        r = r.copy()
        r.loc[gap] = np.nan  # whole rows: every series loses the return that spans the hole
    if suspect is not None:
        s = _upto(suspect, as_of).reindex(index=r.index, columns=r.columns).fillna(False).astype(bool)
        r = r.mask(s)
    return r


class Ctx:
    """A portfolio valued as of a date, with its return history. Build once, pass to the metrics."""

    def __init__(self, holdings: dict, prices: pd.DataFrame, as_of, cfg: RiskConfig,
                 suspect: pd.DataFrame | None = None, meta: dict | None = None):
        tick = [t for t, q in holdings.items() if q > 0]
        if not tick:
            raise ValueError("portfolio has no holdings")
        missing = [t for t in tick if t not in prices.columns]
        if missing:
            raise ValueError(f"no prices for {missing}")
        self.cfg, self.as_of, self.meta, self.tick = cfg, pd.Timestamp(as_of), meta or {}, tick
        px = _upto(prices, as_of).ffill(limit=MAX_FFILL)
        if px.empty:
            raise ValueError("no prices on or before as_of")
        self.px = px
        self.ret = log_returns(prices, as_of, suspect)
        last = px.iloc[-1][tick]
        if last.isna().any():
            raise ValueError(f"no price yet for {list(last[last.isna()].index)}")
        self.qty = pd.Series({t: float(holdings[t]) for t in tick})
        self.V_i = last * self.qty
        self.V = float(self.V_i.sum())
        self.w = self.V_i / self.V

    def rets(self, n: int) -> pd.DataFrame:
        r = self.ret[self.tick].tail(n).dropna()
        if len(r) < 30:
            raise ValueError(f"only {len(r)} return observations; need at least 30")
        return r

    def rp(self, n: int) -> pd.Series:
        """Portfolio return series at today's weights."""
        return self.rets(n) @ self.w


# ---------- B2 ----------
def allocation(ctx: Ctx) -> dict:
    def group(key):
        out: dict = {}
        for t, v in ctx.V_i.items():
            m = ctx.meta.get(t, {})
            k = t if key == "ticker" else (m.get(key) or m.get("asset_class") or "other")
            out[k] = out.get(k, 0.0) + float(v / ctx.V)
        return out

    return {"ticker": group("ticker"), "sector": group("sector"), "asset_class": group("asset_class"),
            "market_value": ctx.V}


# ---------- B3 ----------
def volatility(ctx: Ctx) -> float:
    return float(ctx.rp(ctx.cfg.lookback_days).std(ddof=1) * sqrt(TRADING_DAYS))


def sharpe(ctx: Ctx) -> float:
    rp = ctx.rp(ctx.cfg.lookback_days)
    vol = rp.std(ddof=1) * sqrt(TRADING_DAYS)
    return float((TRADING_DAYS * rp.mean() - ctx.cfg.risk_free_annual) / vol) if vol > 0 else 0.0


# ---------- B4 ----------
def max_drawdown(ctx: Ctx) -> float:
    """Worst peak-to-trough fall of the current-weight value series (negative fraction)."""
    v = (ctx.px[ctx.tick].tail(ctx.cfg.lookback_days + 1) * ctx.qty).sum(axis=1)
    return float((v / v.cummax() - 1).min())


def drawdown_series(ctx: Ctx) -> pd.Series:
    v = (ctx.px[ctx.tick].tail(ctx.cfg.lookback_days + 1) * ctx.qty).sum(axis=1)
    return v / v.cummax() - 1


# ---------- B5 ----------
def _beta(y: pd.Series, x: pd.Series) -> float:
    d = pd.concat([y, x], axis=1, sort=False).dropna()
    if len(d) < 30 or d.iloc[:, 1].var() == 0:
        return 0.0
    return float(d.iloc[:, 0].cov(d.iloc[:, 1]) / d.iloc[:, 1].var())


def beta(ctx: Ctx) -> float:
    if KSE not in ctx.ret:
        return 0.0
    return _beta(ctx.rp(ctx.cfg.lookback_days), ctx.ret[KSE])


def asset_betas(ctx: Ctx) -> dict:
    n = ctx.cfg.lookback_days
    if KSE not in ctx.ret:
        return {t: 0.0 for t in ctx.tick}
    k = ctx.ret[KSE].tail(n)
    return {t: (1.0 if t == KSE else _beta(ctx.ret[t].tail(n), k)) for t in ctx.tick}


# ---------- B6 ----------
def concentration(ctx: Ctx) -> dict:
    hhi = float((ctx.w**2).sum())
    return {"hhi": hhi, "effective_n": 1 / hhi}


# ---------- B7 ----------
def risk_contribution(ctx: Ctx) -> dict:
    cov = ctx.rets(ctx.cfg.lookback_days).cov().values
    w = ctx.w.values
    var = float(w @ cov @ w)
    rc = (w * (cov @ w)) / var if var > 0 else np.zeros_like(w)
    return {t: {"weight": float(wi), "risk_share": float(r)} for t, wi, r in zip(ctx.tick, w, rc)}


# ---------- B8 ----------
def correlation(ctx: Ctx) -> dict:
    c = ctx.rets(ctx.cfg.lookback_days).corr().fillna(0.0)
    for t in c.index:
        c.loc[t, t] = 1.0
    return {"tickers": list(c.index), "matrix": c.values.round(4).tolist()}


# ---------- B9 ----------
def historical_var(ctx: Ctx) -> dict:
    cfg = ctx.cfg
    rp = ctx.rp(cfg.hist_var_days)
    if len(rp) < cfg.hist_var_min_days:
        raise ValueError(f"need {cfg.hist_var_min_days} days of history for VaR, have {len(rp)}")
    q95, q99 = np.quantile(rp, 0.05), np.quantile(rp, 0.01)
    tail = rp[rp <= q95]
    return {"var95_1d": float(-ctx.V * q95), "var99_1d": float(-ctx.V * q99),
            "es95_1d": float(-ctx.V * tail.mean()), "var95_pct": float(-q95), "observations": len(rp)}


def var_history(ctx: Ctx, days: int = 250) -> list[dict]:
    """Daily 1-day historical VaR95 / ES95 / volatility for the last `days` dates, holding TODAY's quantities fixed:
    "what would this portfolio's VaR have been on each past day". Same window and quantile as historical_var."""
    cfg = ctx.cfg
    rp = (ctx.ret[ctx.tick].dropna() @ ctx.w)
    win = rp.rolling(cfg.hist_var_days, min_periods=cfg.hist_var_min_days)
    q95 = win.quantile(0.05)
    vol = win.std() * np.sqrt(252)
    value = (ctx.px[ctx.tick] * ctx.qty).sum(axis=1, min_count=len(ctx.tick)).reindex(rp.index)
    df = pd.DataFrame({"q95": q95, "vol": vol, "v": value}).dropna().tail(days)
    return [{"as_of": d.date().isoformat(), "market_value": float(r.v), "var95_1d": float(-r.v * r.q95),
             "ann_vol": float(r.vol)} for d, r in df.iterrows()]


# ---------- B10 ----------
def monte_carlo_var(ctx: Ctx, regime: str = "calm", seed: int | None = None,
                    paths: int | None = None, horizon: int | None = None) -> dict:
    cfg = ctx.cfg
    paths, horizon = paths or cfg.mc_paths, horizon or cfg.mc_horizon_days
    m = cfg.regime_vol_multiplier.get(regime, 1.0)
    n = len(ctx.tick)
    cov = ctx.rets(cfg.lookback_days).cov().values * m**2 + 1e-12 * np.eye(n)
    L = np.linalg.cholesky(cov)
    rng = np.random.default_rng(seed)
    daily = rng.standard_normal((paths, horizon, n)) @ L.T
    horizon_ret = daily.sum(axis=1)
    pnl = (np.exp(horizon_ret) - 1) @ ctx.V_i.values
    loss = -pnl
    var95, var99 = (max(0.0, float(np.quantile(loss, q))) for q in (0.95, 0.99))
    counts, edges = np.histogram(loss, bins=50)
    return {"var95": var95, "var99": var99, "es95": float(loss[loss >= np.quantile(loss, 0.95)].mean()),
            "paths": paths, "horizon_days": horizon, "regime": regime,
            "histogram": {"counts": counts.tolist(), "edges": edges.round(2).tolist()}}


# ---------- B11 / B12 / D1 ----------
def asset_shock_pct(ticker: str, meta: dict, beta_i: float, shocks: dict, cfg: RiskConfig) -> float:
    """Per-asset return (in percent) for a scenario; see spec section 8 mapping table."""
    k, u = shocks.get("kse100_pct", 0.0), shocks.get("usdpkr_pct", 0.0)
    g, bps = shocks.get("gold_pct", 0.0), shocks.get("rate_bps", 0.0)
    cls, sector = meta.get("asset_class", "equity"), meta.get("sector")
    if cls == "equity":
        sens = cfg.rate_bank_sens_pct_per_100bps if sector == "Banks" else cfg.rate_equity_sens_pct_per_100bps
        return beta_i * k + shocks.get("sector_pct", {}).get(sector, 0.0) + bps / 100 * sens
    if cls == "index":
        return k + bps / 100 * cfg.rate_equity_sens_pct_per_100bps
    if cls == "fx":
        return u
    if cls == "commodity":  # gold is USD-priced, so a rupee fall lifts its PKR value
        return ((1 + g / 100) * (1 + u / 100) - 1) * 100
    return 0.0  # cash / T-bill


def stress(ctx: Ctx, shocks: dict) -> dict:
    betas = asset_betas(ctx)
    by_asset, total = {}, 0.0
    for t in ctx.tick:
        s = asset_shock_pct(t, ctx.meta.get(t, {}), betas[t], shocks, ctx.cfg)
        pnl = float(ctx.V_i[t] * s / 100)
        total += pnl
        by_asset[t] = {"value": float(ctx.V_i[t]), "shock_pct": round(s, 4), "pnl": pnl}
    return {"pnl": total, "pnl_pct": total / ctx.V * 100, "by_asset": by_asset}


# ---------- B13 ----------
def regime(prices: pd.DataFrame, as_of, cfg: RiskConfig, ticker: str = KSE) -> dict:
    r = log_returns(prices[[ticker]], as_of)[ticker]
    vol = (r.rolling(cfg.regime_window).std() * sqrt(TRADING_DAYS)).dropna()
    if len(vol) < 60:
        raise ValueError("not enough KSE-100 history for regime")
    hist = vol.tail(5 * TRADING_DAYS)
    t1, t2 = (float(x) for x in np.quantile(hist, [1 / 3, 2 / 3]))
    cur = float(vol.iloc[-1])
    label = "calm" if cur < t1 else "stressed" if cur > t2 else "volatile"
    return {"regime": label, "kse_vol_20": cur, "thresholds": {"calm_below": t1, "stressed_above": t2}}


# ---------- C5 ----------
def kupiec_lr(breaches: int, days: int, p: float = 0.05) -> float:
    n, t = breaches, days
    ll0 = (t - n) * log(1 - p) + n * log(p)
    ll1 = (t - n) * log(1 - n / t) + (n * log(n / t) if n > 0 else 0.0)
    return float(max(0.0, -2 * ll0 + 2 * ll1))


def var_backtest(ctx: Ctx, days: int = 250) -> dict:
    cfg = ctx.cfg
    rp = ctx.rp(days + cfg.hist_var_days)
    if len(rp) < days + cfg.hist_var_min_days:
        raise ValueError("not enough history for a VaR backtest")
    breach_dates = []
    for i in range(len(rp) - days, len(rp)):
        window = rp.iloc[max(0, i - cfg.hist_var_days): i]
        if rp.iloc[i] < np.quantile(window, 0.05):
            breach_dates.append(str(rp.index[i].date()))
    n = len(breach_dates)
    lr = kupiec_lr(n, days)
    return {"days": days, "breaches": n, "expected": 0.05 * days, "kupiec_lr": lr,
            "p_value": erfc(sqrt(lr / 2)), "accepted": lr < CHI2_95_DF1, "breach_dates": breach_dates}


# ---------- aggregate for the API / nightly job ----------
def compute_risk(holdings: dict, prices: pd.DataFrame, as_of, cfg: RiskConfig, meta: dict | None = None,
                 suspect: pd.DataFrame | None = None) -> dict:
    ctx = Ctx(holdings, prices, as_of, cfg, suspect, meta)
    out = {"as_of": str(ctx.as_of.date()), "allocation": allocation(ctx), "ann_vol": volatility(ctx),
           "sharpe": sharpe(ctx), "max_drawdown": max_drawdown(ctx), "beta_kse100": beta(ctx),
           "concentration": concentration(ctx), "risk_contribution": risk_contribution(ctx),
           "correlation": correlation(ctx), "var": historical_var(ctx)}
    out["drawdown_series"] = [{"date": str(d.date()), "dd": float(v)} for d, v in drawdown_series(ctx).items()]
    if KSE in prices.columns:
        try:
            out["regime"] = regime(prices, as_of, cfg)
        except ValueError:  # not enough KSE-100 history yet; the dashboard simply shows no badge
            pass
    return out
