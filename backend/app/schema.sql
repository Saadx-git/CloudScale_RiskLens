CREATE TABLE users (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  cognito_sub TEXT UNIQUE NOT NULL,
  email TEXT NOT NULL,
  alert_opt_in BOOLEAN NOT NULL DEFAULT TRUE,
  sns_subscription_arn TEXT,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE assets (
  id SERIAL PRIMARY KEY,
  ticker TEXT UNIQUE NOT NULL,
  name TEXT NOT NULL,
  asset_class TEXT NOT NULL CHECK (asset_class IN ('equity','index','commodity','fx','cash')),
  sector TEXT,
  psx_sector_code TEXT
);

CREATE TABLE prices (
  asset_id INT NOT NULL REFERENCES assets(id),
  date DATE NOT NULL,
  open NUMERIC(18,4), high NUMERIC(18,4), low NUMERIC(18,4),
  close NUMERIC(18,4) NOT NULL,
  volume BIGINT,
  suspect BOOLEAN NOT NULL DEFAULT FALSE,   -- corporate-action guard
  source TEXT NOT NULL CHECK (source IN ('daily','backfill','manual')),
  PRIMARY KEY (asset_id, date)
);

CREATE TABLE ingest_runs (
  id BIGSERIAL PRIMARY KEY,
  s3_key TEXT NOT NULL,
  source TEXT NOT NULL,
  price_date DATE,
  rows_inserted INT NOT NULL DEFAULT 0,
  rows_rejected INT NOT NULL DEFAULT 0,
  status TEXT NOT NULL CHECK (status IN ('ok','rejected','skipped')),
  detail JSONB,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE portfolios (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  name TEXT NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE holdings (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  portfolio_id UUID NOT NULL REFERENCES portfolios(id) ON DELETE CASCADE,
  asset_id INT NOT NULL REFERENCES assets(id),
  quantity NUMERIC(18,4) NOT NULL CHECK (quantity > 0),
  avg_cost NUMERIC(18,4),
  UNIQUE (portfolio_id, asset_id)
);

CREATE TABLE risk_snapshots (
  id BIGSERIAL PRIMARY KEY,
  portfolio_id UUID NOT NULL REFERENCES portfolios(id) ON DELETE CASCADE,
  as_of DATE NOT NULL,
  market_value NUMERIC(18,2) NOT NULL,
  ann_vol NUMERIC(8,4), sharpe NUMERIC(8,4), max_drawdown NUMERIC(8,4),
  beta_kse100 NUMERIC(8,4), hhi NUMERIC(8,4),
  var95_1d NUMERIC(18,2), var99_1d NUMERIC(18,2), es95_1d NUMERIC(18,2),
  mc_var95_21d NUMERIC(18,2), mc_var99_21d NUMERIC(18,2),   -- filled by Monte Carlo job
  regime TEXT,
  metrics JSONB NOT NULL,   -- weights, sector split, corr matrix, risk contributions
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE (portfolio_id, as_of)
);

CREATE TABLE scenarios (
  id SERIAL PRIMARY KEY,
  user_id UUID REFERENCES users(id) ON DELETE CASCADE,   -- NULL = preset
  name TEXT NOT NULL,
  shocks JSONB NOT NULL,   -- {"kse100_pct":-15,"usdpkr_pct":25,"gold_pct":0,"rate_bps":0,"sector_pct":{"Banks":-10}}
  source TEXT NOT NULL CHECK (source IN ('preset','custom','ai')),
  prompt TEXT,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE stress_results (
  id BIGSERIAL PRIMARY KEY,
  portfolio_id UUID NOT NULL REFERENCES portfolios(id) ON DELETE CASCADE,
  scenario_id INT NOT NULL REFERENCES scenarios(id) ON DELETE CASCADE,
  pnl NUMERIC(18,2) NOT NULL, pnl_pct NUMERIC(8,4) NOT NULL,
  by_asset JSONB NOT NULL,
  run_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE forecasts (
  id BIGSERIAL PRIMARY KEY,
  asset_id INT NOT NULL REFERENCES assets(id),
  as_of DATE NOT NULL,          -- last price date used as input
  horizon_days INT NOT NULL CHECK (horizon_days IN (5,21)),
  p10 NUMERIC(18,4) NOT NULL, p50 NUMERIC(18,4) NOT NULL, p90 NUMERIC(18,4) NOT NULL,
  model_version TEXT NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE (asset_id, as_of, horizon_days, model_version)
);

CREATE TABLE model_evals (
  model_version TEXT PRIMARY KEY,
  metrics JSONB NOT NULL,   -- per-horizon MAE, RMSE, direction accuracy, band coverage; baseline values
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE regime_history (
  date DATE PRIMARY KEY,
  regime TEXT NOT NULL CHECK (regime IN ('calm','volatile','stressed')),
  kse_vol_20 NUMERIC(8,4) NOT NULL,
  thresholds JSONB NOT NULL
);

CREATE TABLE alert_limits (
  id SERIAL PRIMARY KEY,
  portfolio_id UUID NOT NULL REFERENCES portfolios(id) ON DELETE CASCADE,
  metric TEXT NOT NULL CHECK (metric IN ('var95_1d_pct','max_drawdown','hhi','single_asset_weight')),
  threshold NUMERIC(10,4) NOT NULL,
  active BOOLEAN NOT NULL DEFAULT TRUE,
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),   -- a changed limit restarts the 24 h alert de-duplication
  UNIQUE (portfolio_id, metric)
);

CREATE TABLE alert_events (
  id BIGSERIAL PRIMARY KEY,
  limit_id INT NOT NULL REFERENCES alert_limits(id) ON DELETE CASCADE,
  value NUMERIC(18,4) NOT NULL,
  sns_message_id TEXT,
  sent_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE jobs (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id UUID REFERENCES users(id) ON DELETE CASCADE,   -- NULL for system jobs
  portfolio_id UUID REFERENCES portfolios(id) ON DELETE CASCADE,
  type TEXT NOT NULL CHECK (type IN ('nightly','montecarlo','stress_all','report','csv_import')),
  status TEXT NOT NULL DEFAULT 'queued' CHECK (status IN ('queued','running','done','failed')),
  params JSONB, result JSONB, s3_key TEXT, error TEXT,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  finished_at TIMESTAMPTZ
);

CREATE TABLE ai_reports (
  id BIGSERIAL PRIMARY KEY,
  snapshot_id BIGINT NOT NULL REFERENCES risk_snapshots(id) ON DELETE CASCADE,
  model_id TEXT NOT NULL,
  narrative TEXT NOT NULL,
  input_tokens INT, output_tokens INT,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX ON prices (date);
CREATE INDEX ON risk_snapshots (portfolio_id, as_of DESC);
CREATE INDEX ON forecasts (asset_id, as_of DESC);
