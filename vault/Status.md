# Status (update every step)

Last updated: 2026-11-06 (end of day 1)

## Done
- Bolt 0: repo skeleton, CLAUDE.md, bootstrap APPLIED (tfstate bucket + $50 budget), envs/dev S3 backend works.
- Bolt 1: network APPLIED + verified (43 resources, NAT i-0e87... t4g.micro). Test of app-subnet egress deferred to first ASG instances.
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
- Bedrock model access + SageMaker quota check (console), GitHub repo creation/push, DNS NS-record check, history dataset source, budget screenshot.

## Update 2026-11-06 (later)
- Backend tests written: 8 API tests + 10 engine tests = 18 green (test DB `risklens_test` in the same podman PG). Bolt 3 acceptance met locally (risk < 1 s, presets per-asset P&L, Kupiec test).
- Progress page: `docs/progress.html` (edit the BOLTS array to update).

## Update (Lambdas done locally)
- All 5 Lambda handlers written + 36 tests green (risk engine 10, backend 8, lambdas 18). DBs in podman PG: risklens, risklens_test (backend), risklens_lambda (lambdas).
- analysis_worker: nightly (regime + snapshots + alerts; forecast step TODO in bolt 8), montecarlo, stress_all done; `report` raises NotImplemented until bolt 9.
- KSE100 level scraping (`fetch_kse100` regex) is UNVERIFIED against live PSX (open question 5); gold/USDPKR via Frankfurter response shape also unverified. Check live in bolt 5.
- Alert units: var95_1d_pct in percent of value; max_drawdown breach when drawdown <= -|threshold|; hhi and single_asset_weight as fractions.
- NEXT: Terraform modules (iam, storage, database, auth, messaging, compute, lambdas, scheduler, api_gateway, ml, cdn, dns, monitoring), then ML, Bedrock, frontend.

## Update (network applied)
- NAT is t4g.micro: account allows only Free-Tier instance types (t3.micro, t3.small, t4g.micro, t4g.small, c7i-flex.large, m7i-flex.large, t8i.micro/small). ALWAYS use `terraform plan -target=module.<x>` when other wired modules are unfinished.
- Bolt 2 iam + storage APPLIED + verified (45 resources). Progress page: `python3 scripts/update_progress.py set <bolt> <module> <status> [pct] [note]` (written by a sub-agent; reads docs/progress.json).
- Progress page `docs/progress.html` must be updated (BOLTS array) after every module.

## Progress page (published)
- Artifact URL: https://claude.ai/artifact/MownrpqX1egzABQG2UT7uK (private). After each module: `python3 scripts/update_progress.py ...`, then `python3 scripts/build_artifact.py <scratchpad>/progress.html` and re-publish that same file path with the Artifact tool. Free Tier: Lambda account limit is 10 concurrent (no reserved concurrency); pandas layer arn:aws:lambda:us-east-1:336392948345:layer:AWSSDKPandas-Python312-Arm64:29.

## Checkpoint 2026-11-07 00:00 (break)
- APPLIED: bootstrap, network, iam+storage, database+auth+messaging, and most of compute/lambdas/scheduler/api_gateway (about 29 of 33). Release zip uploaded: releases/backend-9053231.zip. Bedrock model: us.anthropic.claude-haiku-4-5-20251001-v1:0 (Haiku 5.5 NOT enabled; Nova Lite works). GitHub: Saadx-git/CloudScale_RiskLens (private); pushed 39bedc4.
- PAUSED MID-APPLY: tainted ASG `risklens-asg` was being destroyed when the user interrupted. Next: `terraform plan` (targets iam, compute, lambdas, scheduler, api_gateway), expect ASG create + policy; ask approval again. ASG failed first because the AutoScaling service-linked role was still propagating.
- Pushed history contains an old tfplan-b4 (account id + uni email, no creds); user chose to leave history. `.gitignore` now has tfplan*, build/.
- Running cost: NAT + RDS + ALB ~ $0.06/h. `make pause/resume` NOT implemented yet (needs scripts/pause.sh).
- OPEN ASKS: price-history dataset source; SageMaker quota check; DNS subdomain; cut P3 scope?; pause costly resources while away?
- TODO code: ml (build_dataset/train/evaluate + module), bedrock service + whatif/narrative/report PDF, forecast routes, cdn/dns/monitoring modules, frontend, pause/resume scripts, locustfile, simulate_day, README/report.

## Checkpoint 2026-11-07 (after CDN)
- APPLIED too: cdn + monitoring (24 add). Site: https://d32ly73nf0mk2u.cloudfront.net (deployed via scripts/deploy_frontend.sh). PAUSED: ASG 0, RDS+NAT stopped, schedule disabled (scripts/pause.sh; resume.sh restores, RDS needs ~5 min).
- Written, not yet deployed to AWS: report job (analysis-worker zip needs rebuild with reportlab: `make build-lambdas`) and signed-URL code in backend (needs `make release-backend` + new release_key + upload). cdn module also writes SSM /risklens/cf/domain (needs one more apply: it was added after the plan).
- Cognito CLI hangs on this machine; use boto3 for cognito-idp calls.
- User decisions: ML paused until dataset chosen (local XGBoost training then SageMaker endpoint is the plan); keep P3 features; free-domain research / Route 53 registration is the user's step; pause costly resources when idle.
- NEXT (when user is ready): resume, deploy new release + lambdas, browser E2E, load test (needs servers), then pause. Dataset needed for any real risk numbers.

## Checkpoint 2026-11-07 (integration review)
- RESUMED everything (resume.sh also re-enabled the schedule; schedule state now ignored by Terraform). Servers run release backend-ddea88d (Bedrock fallback). Lambdas fixed: pg8000==1.31.6 + scramp==1.5.0 (scramp 1.5.0 + pg8000 1.31.2 broke DB connect in Lambda; local tests could not catch it).
- SYNTHETIC TEST DATA loaded in live RDS (user-approved): prices 2023-11..2026-11-05 for 19 series via prices/backfill/*.csv, plus test portfolio 'Integration test' for risklens-test@example.invalid. MUST WIPE before real data: TRUNCATE prices, ingest_runs, risk_snapshots, regime_history, stress_results, ai_reports, alert_events, jobs etc. (via SSM run-command on an instance) and delete s3 prices/backfill/2023-2026.csv + raw.
- Bedrock: Anthropic Haiku 4.5 intermittently returns 'use case details not submitted' -> user must submit the Anthropic use-case form in the Bedrock console; Nova Lite fallback works (us.amazon.nova-lite-v1:0).
- PSX market-watch returned 403 to the scraper (open question 2). Do not try header tricks (classifier blocked it). User to supply the working request. KSE100 index (home page) and Frankfurter parse OK.
- scripts/integration_check.py runs 25+ end-to-end checks through CloudFront. docs/architecture.png, REPORT-DRAFT.md, DEMO-SCRIPT.md written.

## Checkpoint 2026-11-07 03:30 (end of day)
- REAL DATA LIVE; 24/24 end-to-end checks pass on AWS. Everything PAUSED (only ALB bills). Synthetic data wiped.
- Next session: user runs scripts/fetch_daily.py after market close; ML (local XGBoost -> SageMaker serverless) when user says go; DNS when domain known; load test + DLQ drill + crash-day; screenshots/report/video.
- Pages: progress https://claude.ai/artifact/MownrpqX1egzABQG2UT7uK ; architecture guide https://claude.ai/artifact/McCED7aBrfuswdASPy2yKE (docs/ARCHITECTURE.html, built by scripts/build_architecture_guide.py).

## Checkpoint 2026-11-07 afternoon (final)
- LIVE: everything incl. SageMaker endpoint risklens-forecast (xgb-v2, local-trained: training quota 0), Nova 2 Lite, branded Cognito UI, dark redesign, delete account. 27/27 end-to-end, 65 tests.
- Laptop cron runs scripts/fetch_daily.py 17:30/19:30/21:30 PKT Mon-Fri; while paused files go to pending/daily and resume.sh loads them.
- Release key now backend-afc1277; deploy = upload release, set release_key in tfvars, plan -target=module.compute, apply (ASG auto instance refresh).
- Left: DNS (needs domain), video (user), final report PDF. Pause with `make pause` when not demoing.
