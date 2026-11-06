# Data model

Exact DDL: `backend/app/schema.sql` (spec section 7). 16 tables: users, assets, prices, ingest_runs, portfolios, holdings, risk_snapshots, scenarios, stress_results, forecasts, model_evals, regime_history, alert_limits, alert_events, jobs, ai_reports.
Universe: 15 stocks + KSE100, GOLD, USDPKR, TBILL (`scripts/seed/assets.csv`). Presets: `scripts/seed/scenarios.json`.
`prices.source` in (daily, backfill, manual). `jobs.type` in (nightly, montecarlo, stress_all, report, csv_import).
