# Backend (backend/app)

Run local: PG in podman -> `DB_HOST=localhost DB_PORT=5433 DB_PASSWORD=localdev DEV_AUTH=1 USE_FAKES=1 .venv/bin/uvicorn app.main:app --app-dir backend` (needs repo root on PYTHONPATH for `risk_engine`).
Migrate: `cd backend && DB_HOST=localhost DB_PORT=5433 DB_PASSWORD=localdev ../.venv/bin/python -m alembic upgrade head`. Seed: `python scripts/seed/seed.py` (same env).
Tests: `.venv/bin/python -m pytest` (pyproject sets pythonpath).

Files: config.py (env+SSM, lru_cache), db.py (async engine), auth.py (JWKS / DEV_AUTH, users upsert), deps.py (owned_portfolio), errors.py ({"error":{code,message}}), schemas.py, services/{risk,queue,storage,notify}.py, routers/*.
Implemented routes (prefix /api/v1, /healthz also at root): me, data-status, assets, assets/{t}/prices, regime, portfolios CRUD, holdings PUT, uploads, risk, risk/history, var-backtest, stress, scenarios, jobs (create/get), limits, admin uploads + ingest-runs, loadtest/burn.
NOT yet: whatif, narrative (Bolt 9), forecast, forecasts/evaluation, forecasts/backtest (Bolt 8), services/bedrock.py, sagemaker.py, forecast.py.
Fakes: USE_FAKES=1 -> in-memory queue/notifier/storage (module singletons `_fake`).
