# Status (update every step)

Last updated: 2026-11-06 (end of day 1)

## Done
- Bolt 0: repo skeleton, CLAUDE.md, bootstrap APPLIED (tfstate bucket + $50 budget), envs/dev S3 backend works.
- Bolt 1: `infra/modules/network` written + planned (43 add) - **NOT applied** (user said "not yet").
- Bolt 3 (partial): `risk_engine/` complete + 10 tests green. Backend skeleton: config, db, auth (Cognito + DEV_AUTH), schemas, services (queue/storage/notify fakes+real, risk), routers (meta, portfolios, risk, scenarios, jobs, limits, admin, loadtest), Alembic 0001, seeds. Local Postgres 16 in podman (`risklens-pg`, port 5433) migrated + seeded.

## In progress
- Backend tests (httpx + local PG) - not written yet. Then: sample price generator, `/portfolios/{id}/risk` < 1 s check.

## Next (order)
1. Backend tests + sample data (finish Bolt 3 accept).
2. Lambdas code: price_fetcher, prices_ingest, csv_ingest, analysis_worker, market_api (+ shared pg8000 db helper), unit tests with fakes.
3. Terraform modules (write + plan only, no apply): iam, storage, database, auth, messaging, compute, lambdas, scheduler, ml, api_gateway, cdn, dns, monitoring.
4. ML scripts (build_dataset/train/evaluate, features shared module), Bedrock service (whatif/narrative), report PDF.
5. Frontend (React/Vite/TS).
6. Makefile targets, pause/resume scripts, README, simulate_day.py, locustfile.

## Waiting on user
- Approval to apply Bolt 1 network (plan saved, regenerate before apply: `terraform plan -out=tfplan` in infra/envs/dev).
- Bedrock model access + SageMaker quota check (console), GitHub repo creation/push, DNS NS-record check, history dataset source, budget screenshot.

## Update 2026-11-06 (later)
- Backend tests written: 8 API tests + 10 engine tests = 18 green (test DB `risklens_test` in the same podman PG). Bolt 3 acceptance met locally (risk < 1 s, presets per-asset P&L, Kupiec test).
- Progress page: `docs/progress.html` (edit the BOLTS array to update).
