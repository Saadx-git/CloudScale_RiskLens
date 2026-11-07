# AI-DLC Log

One entry per bolt (template: docs/SPEC.md section 16).

## Bolt 0: Bootstrap (2026-11-06)
- Inception: read docs/SPEC.md + docs/SETUP.md; solo build (spec assumes two members); spec section 17 is the build order.
- Construction: repo skeleton (spec section 16), CLAUDE.md, `infra/bootstrap` (state bucket + budget), `infra/envs/dev` S3 backend via gitignored `backend.hcl` (no account ID in tracked files). terraform plan 6 add / 0 change / 0 destroy; applied after explicit user approval.
- Changes from AI proposal / user decisions: budget fixed at $50 (SETUP example used $100); budget alerts go to the user's university email; CLAUDE.md rule changed from "humans run apply" to "apply only after explicit in-session approval" per the user's instruction; added a TLS-only bucket policy to the state bucket (spec section 14); docs moved to docs/SPEC.md and docs/SETUP.md; AI-DLC rule install skipped per user.
- Operations: state bucket versioned + SSE-S3 + public access blocked; budget `risklens-monthly` $50 with ACTUAL 50/80/100% and FORECASTED 100%; `terraform init` + plan in envs/dev works on the S3 backend (lockfile acquired). Dated budget screenshot for the report still to be taken by the user (console).
- Not done in bolt 0 (need the user): Bedrock model access, SageMaker quota check, GitHub repo + instructor invite, DNS NS-record check. Note: CLI identity is IAM user Saad_RiskLens, not `risklens-deployer`.
- Notes for next bolt: bolt 1 network.

## Bolt 1: Network (2026-11-06)
- Inception/Construction: `infra/modules/network` (VPC, 6 subnets, IGW, NAT instance, 3 route tables, S3 gateway endpoint, 5 SGs, `risklens-nat` role). Plan 43 add / 0 change / 0 destroy, applied by Claude after the user's explicit approval.
- Changes from AI proposal: first apply failed on `t4g.nano` ("not eligible for Free Tier" on this account); switched the NAT to `t4g.micro` (cheapest allowed arm64), re-planned (2 add) and applied. Also applied with `-target=module.network` so unfinished modules were not included.
- Operations: 6 subnets in 2 AZs; `rt-db` local route only; only `sg-alb` has a 0.0.0.0/0 ingress; `sg-db` no egress; NAT running (source/dest check off, IMDSv2 required) and Online in SSM. Throwaway-instance test in app-a deferred: the first ASG instances prove app-subnet egress.
- Notes for next bolt: this account only permits Free-Tier instance types (t3.micro, t4g.micro/small, t3.small, c7i-flex.large ...). RDS db.t4g.micro still to be confirmed.

## Bolt 2: Storage + IAM (2026-11-06)
- Construction: `modules/iam` (9 roles, explicit actions/ARNs, ARNs built from deterministic names so IAM precedes resources) and `modules/storage` (4 buckets). Targeted plan 45 add / 0 change / 0 destroy; applied by Claude after the user's explicit approval.
- Design notes: frontend/reports bucket policies (OAC + TLS-only) are deferred to the cdn module because a bucket has one policy; Bedrock statement is omitted until `bedrock_resource_arns` is set.
- Operations: versioning on uploads/reports/data; lifecycle rules present (uploads expire 7 d, reports tiering, data raw->IA); BPA on all 4; scan of all `risklens-*` role policies found no wildcard actions and no AdministratorAccess.

## Bolts 4-7, 11 infrastructure (2026-11-06 to 2026-11-07)
- Construction: modules database, auth, messaging (16 resources, applied after approval); compute, lambdas, scheduler, api_gateway (30 add / 3 change).
- Changes / incidents: (1) a Terraform plan file (`tfplan-b4`) was committed and pushed by mistake; it holds the account ID and an email but no credentials; `.gitignore` now has `tfplan*` and `build/`, history left as-is on the user's decision. (2) First ASG create failed because the AutoScaling service-linked role was still propagating; the failed ASG was replaced after the user re-approved. (3) The user interrupted the replacement mid-way, which left a stale S3 state lock; cleared with `terraform force-unlock` after confirming no run was active. (4) Lambda reserved concurrency dropped: account limit is 10, so SQS `maximum_concurrency = 3` is used instead.
- Operations: RDS private/encrypted at 10.20.20.x; Cognito pool + admin group; SQS redrive 3; two ALB targets healthy and `/healthz` 200 via ALB; Bedrock Haiku 4.5 and Nova Lite invoke OK (Haiku 5.5 not enabled).

## Bolts 10 and 12 infrastructure (2026-11-07)
- Construction: modules cdn (CloudFront with S3 frontend, ALB `/api/*`, signed `/reports/*`, SPA rewrite function, signing key in SSM) and monitoring (dashboard + 14 alarms); `config.json` managed by Terraform. Plan 24 add / 4 change / 0 destroy; applied after the user's approval.
- Design changes from the spec: no custom domain yet, so the SPA and API share one CloudFront HTTPS origin (`/api/*` proxied to the ALB over HTTP) to avoid mixed-content blocking; SPA routing uses a CloudFront Function instead of 403/404 error rewriting, which would also have rewritten API errors.
- Also: scale bounds `min_size` ignored by Terraform so `make pause`/`resume` own them; frontend deployed with `scripts/deploy_frontend.sh` after approval; site returns 200 for `/`, `/portfolios`, `/config.json`.

## Integration review on real data (2026-11-07)
- Real dataset loaded (46,322 rows, 2017 to 6 Nov 2026, 19 series; 16 corporate-action days flagged); synthetic test data wiped first (user-approved).
- Bugs found only by running on AWS and on real data, all fixed and re-verified: pg8000/scramp version mismatch in Lambda bundles; worker segfault inside the AWS SDK for pandas layer (worker now bundles its own numpy/pandas); multi-column long-gap masking in the risk engine (pandas 3 shape rule); price-fetcher S3 HEAD needing list permission.
- PSX refuses requests from AWS addresses; the daily fetch moved to `scripts/fetch_daily.py`, run from the user's machine (user's curl method). Bulk historical fetching was done by the user running `scripts/backfill/fetch_psx_eod.py` themselves.
- Result: `scripts/integration_check.py` 24/24 checks passed through CloudFront; then `make pause`.

## Bolts 8, 9, 12, 13: ML, fixes, drills and UX (2026-11-07)
- User changes: Claude Haiku dropped, Amazon Nova 2 Lite primary (Nova Lite fallback); the user asked for a 3-4 month training window; the user asked for a story homepage, dark trading-terminal UI with bold animation, full-width cards, scroll-linked side slides, alert resend button and delete account; the user approved framer-motion.
- Fixes found in use: alarm emails on prices-ingest (file uploaded while RDS was starting) -> daily files parked under `pending/` while paused and loaded by `resume.sh`; market-api returns 503 instead of crashing when the DB is down; user email showed `<sub>@unknown` (access token had no email scope) -> `aws.cognito.signin.user.admin` scope + repair on next sign-in; alert subscription had gone to that placeholder -> opt-in always re-subscribes the current email; browser CSV upload "Failed to fetch" (S3 CORS allowed only localhost); Nova 2 Lite model ID was deployed before its IAM ARNs (calls silently fell back) -> IAM applied and verified in CloudWatch; worker read `FORECAST_ENDPOINT` but Terraform sets `SAGEMAKER_ENDPOINT`.
- ML: walk-forward evaluation (13 monthly folds, 56 variants). The 3-4 month window was ~20% worse than a no-change baseline (overfits); the chosen model is a 6-month window with predictions shrunk to 22% (xgb-v2): about equal to no-change, 21-day direction 62.6%. SageMaker training quota is 0 on this account, so the same script trained locally and the artifact runs on the serverless endpoint `risklens-forecast` (endpoint output identical to the local model). Backtest dates limited to before the production training window.
- Operations: load test PASS (21k requests, 0.07% errors, CPU 98%, 2 -> 4 -> 2 instances, 0 target 5xx); DLQ drill PASS (DLQ after 3 receives, alarm in 2 min); crash-day PASS (ingest to nightly ~24 s, exact cleanup); end-to-end `integration_check.py` 27/27 incl. forecast routes; 65 automated tests.
