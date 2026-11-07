import numpy as np
import pandas as pd
import pytest

from risk_engine import (
    Ctx,
    RiskConfig,
    asset_betas,
    compute_risk,
    historical_var,
    kupiec_lr,
    monte_carlo_var,
    regime,
    risk_contribution,
    stress,
    var_backtest,
    volatility,
)
from risk_engine.core import asset_shock_pct


def prices_from_returns(rets: dict, start=100.0, end="2026-11-06") -> pd.DataFrame:
    n = len(next(iter(rets.values())))
    idx = pd.bdate_range(end=end, periods=n + 1)
    return pd.DataFrame({t: start * np.exp(np.concatenate([[0], np.cumsum(r)])) for t, r in rets.items()}, index=idx)


def test_two_asset_vol_and_risk_contribution():
    n = 252
    a = np.where(np.arange(n) % 2 == 0, 0.01, -0.01)
    px = prices_from_returns({"A": a, "B": 2 * a})  # both end at 100 -> equal weights
    ctx = Ctx({"A": 1, "B": 1}, px, px.index[-1], RiskConfig())
    std_a = 0.01 * np.sqrt(n / (n - 1))
    assert volatility(ctx) == pytest.approx(1.5 * std_a * np.sqrt(252), rel=1e-9)
    rc = risk_contribution(ctx)
    assert rc["A"]["risk_share"] == pytest.approx(1 / 3)
    assert rc["B"]["risk_share"] == pytest.approx(2 / 3)


def test_historical_var_matches_normal_analytic():
    rng = np.random.default_rng(1)
    r = rng.normal(0, 0.01, 200_000)
    px = prices_from_returns({"A": r})
    cfg = RiskConfig(hist_var_days=300_000, lookback_days=300_000)
    ctx = Ctx({"A": 10}, px, px.index[-1], cfg)
    v = historical_var(ctx)
    assert v["var95_1d"] == pytest.approx(ctx.V * 1.6449 * 0.01, rel=0.02)
    assert v["var99_1d"] == pytest.approx(ctx.V * 2.3263 * 0.01, rel=0.02)
    assert v["es95_1d"] > v["var95_1d"]


def test_monte_carlo_var_matches_analytic():
    rng = np.random.default_rng(2)
    px = prices_from_returns({"A": rng.normal(0, 0.01, 200_000)})
    cfg = RiskConfig(lookback_days=300_000, mc_paths=20_000)
    ctx = Ctx({"A": 10}, px, px.index[-1], cfg)
    mc = monte_carlo_var(ctx, seed=3)
    expected = ctx.V * (1 - np.exp(-1.6449 * 0.01 * np.sqrt(21)))
    assert mc["var95"] == pytest.approx(expected, rel=0.04)
    assert len(mc["histogram"]["counts"]) == 50
    stressed = monte_carlo_var(ctx, regime="stressed", seed=3)
    assert stressed["var95"] > mc["var95"] * 1.4


META = {
    "BANK": {"sector": "Banks", "asset_class": "equity"},
    "OIL": {"sector": "Oil & Gas Exploration", "asset_class": "equity"},
    "KSE100": {"sector": "Index", "asset_class": "index"},
    "GOLD": {"asset_class": "commodity"},
    "USDPKR": {"asset_class": "fx"},
    "TBILL": {"asset_class": "cash"},
}


def test_stress_mapping_per_class():
    cfg = RiskConfig()
    s = {"kse100_pct": -10, "usdpkr_pct": 25, "gold_pct": 10, "rate_bps": 100, "sector_pct": {"Oil & Gas Exploration": -5}}
    assert asset_shock_pct("OIL", META["OIL"], 1.2, s, cfg) == pytest.approx(1.2 * -10 - 5 - 1.5)
    assert asset_shock_pct("BANK", META["BANK"], 1.2, s, cfg) == pytest.approx(1.2 * -10 + 0.5)
    assert asset_shock_pct("KSE100", META["KSE100"], 1.0, s, cfg) == pytest.approx(-10 - 1.5)
    assert asset_shock_pct("USDPKR", META["USDPKR"], 0, s, cfg) == 25
    assert asset_shock_pct("GOLD", META["GOLD"], 0, s, cfg) == pytest.approx(37.5)  # 1.10 * 1.25 - 1
    assert asset_shock_pct("TBILL", META["TBILL"], 0, s, cfg) == 0


def test_stress_end_to_end_pnl():
    rng = np.random.default_rng(4)
    kse = rng.normal(0, 0.01, 300)
    px = prices_from_returns({"KSE100": kse, "BANK": 1.5 * kse + rng.normal(0, 0.002, 300), "TBILL": np.zeros(300)})
    ctx = Ctx({"BANK": 100, "TBILL": 50}, px, px.index[-1], RiskConfig(), meta=META)
    betas = asset_betas(ctx)
    assert betas["BANK"] == pytest.approx(1.5, abs=0.1)
    res = stress(ctx, {"kse100_pct": -10})
    assert res["by_asset"]["TBILL"]["pnl"] == 0
    assert res["pnl"] == pytest.approx(ctx.V_i["BANK"] * betas["BANK"] * -0.10)
    assert res["pnl_pct"] == pytest.approx(res["pnl"] / ctx.V * 100)


def test_kupiec_known_values():
    assert kupiec_lr(10, 200) == pytest.approx(0.0, abs=1e-9)  # breach rate equals p exactly
    # hand check: T=250, N=20 at p=5%  (value computed independently below)
    expected = -2 * (230 * np.log(0.95) + 20 * np.log(0.05)) + 2 * (230 * np.log(230 / 250) + 20 * np.log(20 / 250))
    assert kupiec_lr(20, 250) == pytest.approx(expected)
    assert kupiec_lr(20, 250) > 3.84 > kupiec_lr(15, 250)


def test_var_backtest_runs_and_is_reasonable():
    rng = np.random.default_rng(5)
    px = prices_from_returns({"A": rng.normal(0, 0.01, 1000)})
    ctx = Ctx({"A": 10}, px, px.index[-1], RiskConfig())
    bt = var_backtest(ctx)
    assert 0 <= bt["breaches"] <= 40 and bt["accepted"] is True
    assert bt["expected"] == 12.5


def test_regime_labels():
    rng = np.random.default_rng(6)
    base = rng.normal(0, 0.008, 1000)
    calm = prices_from_returns({"KSE100": np.concatenate([rng.normal(0, 0.02, 900), base[:100]])})
    wild = prices_from_returns({"KSE100": np.concatenate([base[:900], rng.normal(0, 0.03, 100)])})
    cfg = RiskConfig()
    assert regime(calm, calm.index[-1], cfg)["regime"] == "calm"
    assert regime(wild, wild.index[-1], cfg)["regime"] == "stressed"


def test_as_of_never_reads_future_prices():
    rng = np.random.default_rng(7)
    px = prices_from_returns({"KSE100": rng.normal(0, 0.01, 800), "A": rng.normal(0, 0.012, 800)})
    as_of = px.index[600]
    cfg = RiskConfig()
    base = compute_risk({"A": 5}, px, as_of, cfg, META)
    poisoned = px.copy()
    poisoned.iloc[601:] *= 50
    assert compute_risk({"A": 5}, poisoned, as_of, cfg, META) == base


def test_suspect_days_are_excluded():
    rng = np.random.default_rng(8)
    r = rng.normal(0, 0.01, 400)
    r[200] = 0.5  # corporate action jump
    px = prices_from_returns({"A": r})
    sus = pd.DataFrame(False, index=px.index, columns=px.columns)
    sus.iloc[201, 0] = True
    cfg = RiskConfig(lookback_days=400)
    with_flag = volatility(Ctx({"A": 1}, px, px.index[-1], cfg, suspect=sus))
    without = volatility(Ctx({"A": 1}, px, px.index[-1], cfg))
    assert with_flag < without / 2


def test_returns_across_a_long_data_gap_are_ignored():
    rng = np.random.default_rng(9)
    r = rng.normal(0, 0.01, 400)
    px = prices_from_returns({"A": r})
    idx = px.index.to_list()
    shifted = px.copy()
    shifted.index = [d if i < 200 else d + pd.Timedelta(days=400) for i, d in enumerate(idx)]  # a 400-day hole after row 199
    shifted.iloc[200:] *= 3.0  # and a huge level change across it
    cfg = RiskConfig(lookback_days=399)
    v_gap = volatility(Ctx({"A": 1}, shifted, shifted.index[-1], cfg))
    v_ref = volatility(Ctx({"A": 1}, px, px.index[-1], cfg))
    assert v_gap == pytest.approx(v_ref, rel=0.05)  # without the mask the 3x jump would dominate


def test_stale_prices_are_not_carried_forward_for_long():
    rng = np.random.default_rng(10)
    px = prices_from_returns({"KSE100": rng.normal(0, 0.01, 300), "A": rng.normal(0, 0.01, 300)})
    px.iloc[200:, 1] = np.nan  # symbol A stops trading for 100 rows
    from risk_engine import log_returns

    r = log_returns(px, px.index[-1])
    assert r["A"].iloc[200:205].notna().sum() <= 5 and r["A"].iloc[210:].isna().all()
    assert r["KSE100"].notna().all()


def test_long_gap_masking_works_with_many_columns():
    rng = np.random.default_rng(11)
    px = prices_from_returns({"KSE100": rng.normal(0, 0.01, 120), "A": rng.normal(0, 0.01, 120), "B": rng.normal(0, 0.01, 120)})
    idx = px.index.to_list()
    px.index = [d if i < 60 else d + pd.Timedelta(days=60) for i, d in enumerate(idx)]  # one 60-day hole in the middle
    from risk_engine import log_returns

    r = log_returns(px, px.index[-1])
    assert r.shape == (120, 3) and int(r.isna().any(axis=1).sum()) == 1  # exactly the one return across the hole is dropped


def test_var_history_ends_at_todays_var():
    from risk_engine import var_history
    rng = np.random.default_rng(3)
    px = prices_from_returns({"A": rng.normal(0, 0.01, 600), "B": rng.normal(0, 0.02, 600)})
    ctx = Ctx({"A": 10, "B": 5}, px, px.index[-1], RiskConfig())
    h = var_history(ctx, days=120)
    assert len(h) == 120 and h[-1]["as_of"] == px.index[-1].date().isoformat()
    assert abs(h[-1]["var95_1d"] - historical_var(ctx)["var95_1d"]) < 1e-6 * h[-1]["var95_1d"]
