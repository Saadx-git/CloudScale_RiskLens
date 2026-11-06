# RiskLens

Portfolio risk and forecast lab for Pakistani retail investors (CS-4075 CloudScale project) on AWS.
Users enter PSX holdings; RiskLens computes volatility, Sharpe, beta, drawdown, VaR (historical and Monte Carlo),
runs stress scenarios (including plain-language what-ifs through Amazon Bedrock) and forecasts price ranges with a SageMaker model.
Output is analytical, not investment advice.

Full spec: [docs/SPEC.md](docs/SPEC.md) | Tooling: [docs/SETUP.md](docs/SETUP.md) | Build log: [AI-DLC-LOG.md](AI-DLC-LOG.md)

## Architecture
Browser -> CloudFront (HTTPS; S3 site, `/api/*` to the ALB, `/reports/*` signed) -> ALB -> EC2 Auto Scaling group (FastAPI, 2-4 x t3.micro)
-> RDS PostgreSQL. Cognito sign-in. Daily prices: EventBridge Scheduler -> `price-fetcher` Lambda -> S3 -> `prices-ingest` -> RDS ->
SQS -> `analysis-worker` (regime, snapshots, alerts via SNS). Public `GET /market` through API Gateway + Lambda.
Private subnets reach AWS APIs through a NAT *instance*; S3 uses a gateway endpoint. Diagram: `docs/architecture.png` (to be added).

## Layout
`infra/` Terraform (bootstrap, envs/dev, modules) | `risk_engine/` pure numpy/pandas | `backend/` FastAPI + Alembic |
`lambdas/` five Lambdas + shared | `frontend/` React + Vite | `scripts/` build, seed, pause/resume, backfill, load test | `ml/` forecasting (pending)

## Setup (once)
1. AWS CLI profile `risklens` (us-east-1), Terraform >= 1.10, Python 3.12, Node 20, Podman.
2. `python3.12 -m venv .venv && .venv/bin/pip install -r backend/requirements-dev.txt pg8000 beautifulsoup4 reportlab`
3. `cd infra/bootstrap && cp terraform.tfvars.example terraform.tfvars` (set your email) then `terraform init && terraform apply`.
4. `cd infra/envs/dev && cp backend.hcl.example backend.hcl terraform.tfvars.example terraform.tfvars` (edit both), then
   `terraform init -backend-config=backend.hcl`.
5. Local database for tests: `podman run -d --name risklens-pg -e POSTGRES_PASSWORD=localdev -e POSTGRES_USER=risklens -e POSTGRES_DB=risklens -p 127.0.0.1:5433:5432 postgres:16`,
   then create databases `risklens_test` and `risklens_lambda`. Run `make test`.

## Deploy
`make build-lambdas` -> `make release-backend` -> upload `dist/backend-<sha>.zip` to `s3://risklens-data-<acct>/releases/` ->
set `release_key` in tfvars -> `terraform plan -out=tfplan` / review / apply. Frontend: `make deploy-frontend`.
Idle: `make pause` (app servers, RDS, NAT, schedule); `make resume`. The ALB keeps billing (about $0.03/hour).

## Data sources
- PSX Market Watch (`dps.psx.com.pk/market-watch`), daily after close.
- Historical dataset: *to be decided by the team* (normalize with `scripts/backfill/normalize.py`).
- Frankfurter API for gold (XAU) and USD/PKR.

## Models
Bedrock: `us.anthropic.claude-haiku-4-5-20251001-v1:0` (Claude Haiku 4.5; Amazon Nova Lite also verified). Haiku 5.5 is not enabled on this account.

## Known limitations
No corporate-action (split/bonus) adjustment: one-day moves beyond +/-11% are flagged `suspect` and excluded. CloudFront-to-ALB traffic is
HTTP until the ALB has a certificate. TLS to RDS is encrypted but the RDS CA is not verified. The ingest-missing alarm uses a 2-day window.

## Teardown
See docs/SPEC.md section 19: disable the schedule, set `force_destroy = true` on buckets and apply, `terraform destroy` in `infra/envs/dev`,
check leftovers (log groups, ENIs, snapshots), destroy `infra/bootstrap` last, delete the deployer user and its keys.
