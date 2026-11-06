# risk_engine (numpy+pandas only)

Build a `Ctx(holdings{ticker:qty}, prices DataFrame[dates x tickers], as_of, RiskConfig, suspect=None, meta{ticker:{asset_class,sector}})` then call: allocation, volatility, sharpe, max_drawdown, beta, asset_betas, concentration, risk_contribution, correlation, historical_var, monte_carlo_var(ctx, regime, seed), stress(ctx, shocks), var_backtest(ctx). `regime(prices, as_of, cfg)` and `kupiec_lr(n, T)` are standalone. `compute_risk(...)` aggregates the sync dashboard.
Config: `config/risk.yaml` (`load_config`). Shock units are percent. Drawdown is a negative fraction. Everything slices by as_of (tested). Tests: `tests/risk_engine/test_core.py`.
TODO: compute_risk should not fail when regime history is too short (wrap regime in try/except).
