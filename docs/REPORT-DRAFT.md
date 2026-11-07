# RiskLens: project report

CS-4075 CloudScale semester project, solo build. Account IDs, emails and ARNs are blurred or omitted in all screenshots.

## 1. Description
RiskLens is a portfolio risk and forecast lab for Pakistani retail investors. Users enter PSX holdings (form or CSV); the platform computes
volatility, Sharpe, beta, drawdown, VaR (historical and Monte Carlo), runs stress scenarios (presets, sliders and plain-language what-ifs),
forecasts price ranges, backtests how the numbers held up (Kupiec VaR test and forecast-vs-realized), and emails limit alerts. Users can sign up themselves, generate a 7-page PDF risk report with charts, and delete their account. The interface is a dark trading-terminal style React app (framer-motion animation, a story homepage).
Prices refresh daily from PSX Market Watch. Output is analytical, not investment advice.
Architecture: see the figure below (guide: `docs/ARCHITECTURE.html`). Live site: **https://app.risklens.dpdns.org** (Route 53 hosted zone, HTTPS via ACM; API at https://api.risklens.dpdns.org; the CloudFront address also still works).

![RiskLens architecture](architecture.png)

Data: real dataset of 46,322 rows, 2017-01-02 to 2026-11-06, 19 series, 0 rejected rows; 16 corporate-action days are flagged `suspect`
(one-day stock moves beyond +/-11%) and excluded rather than adjusted.

## 2. Service justification (one line each; screenshot per phase)
| Phase | Service and how RiskLens uses it | Evidence (screenshots below, in sections 5 and 8, or in the demo) |
|---|---|---|
| 1 Networking | VPC 10.20.0.0/16, 6 subnets in 2 AZs, IGW, NAT *instance* (cost), S3 gateway endpoint, 5 SG-to-SG security groups, no SSH (SSM only) | subnets, route tables (`rt-db` has no default route), SG list |
| 2 Compute | EC2 Auto Scaling (t3.micro, 2-4, CPU target 50%) behind an ALB; FastAPI + numpy/pandas risk engine | ASG scaling graph, target health |
| 3 Storage + CDN | 4 S3 buckets (versioning, lifecycle, TLS-only, public access blocked), CloudFront (site, `/api/*`, signed `/reports/*`) | bucket lifecycle, distribution |
| 4 Data | RDS PostgreSQL 16 (db.t4g.micro, private, encrypted, SSL enforced, single AZ) | RDS details, parameter group |
| 5 Serverless | 5 Lambdas: price-fetcher, prices-ingest, csv-ingest, analysis-worker, market-api (+ HTTP API with throttling) | function list, a CloudWatch invocation |
| 6 Messaging | SQS jobs queue + DLQ (maxReceiveCount 3), SNS for user alerts and ops alarms | queue config, DLQ drill, alert email |
| 7 Identity | Cognito (PKCE, `admin` group, self sign-up, managed login v2 with dark branding), 9 least-privilege IAM roles, no wildcard actions, no AdministratorAccess | user pool, role policy |
| 8 DNS/Monitoring/Cost | Route 53 hosted zone for **risklens.dpdns.org** (app. -> CloudFront, api. -> ALB, ACM HTTPS); CloudWatch dashboard + 14 alarms (12 defined in Terraform, 2 created by the target-tracking scaling policy; counted with `describe-alarms`), AWS Budget $50 with 50/80/100% alerts, `make pause`/`resume` | dashboard, alarms, dated budget screenshot |
| 9 Version control | Private GitHub repo, one commit per step, `AI-DLC-LOG.md` | git log, log file |
| 10 AI/ML | Bedrock Amazon Nova 2 Lite (`us.amazon.nova-2-lite-v1:0`, Nova Lite fallback) for what-if parsing and the narrative; SageMaker XGBoost for forecasting | what-if run, evaluation table |

SageMaker vs Bedrock: SageMaker learns numeric patterns from RiskLens's own price history; Bedrock turns language into structured shocks and
explains results. Every number shown to users comes from the risk engine or the forecast model, never from the LLM.

Demo video: https://youtu.be/LqD3E42H8Ls (also `Risk_Lens_Demo.mp4` in the repository).

Source code: private repository https://github.com/Saadx-git/CloudScale_RiskLens (tag `v1.0`; the course TA is added as a collaborator).

### Why RiskLens needs each service
| Service | Why this application needs it |
|---|---|
| VPC, subnets, NAT instance | The database and app servers must not be reachable from the internet; app servers still need outbound calls (Bedrock, SageMaker, Cognito keys), hence private subnets with a NAT instance (cheaper than a NAT Gateway for this traffic). |
| EC2 Auto Scaling + ALB | Risk calculations (VaR, correlation, stress tests) are CPU-heavy NumPy work on every dashboard view; load varies (after market close, before results), so CPU target tracking adds instances under load and the ALB spreads requests and routes around unhealthy servers. |
| S3 | User-uploaded holdings CSVs, daily price files and generated PDF reports are files, not rows; S3 holds them durably and triggers processing on upload. |
| CloudFront | Serves the React app and the reports globally over HTTPS, proxies `/api/*` to the ALB (one HTTPS origin, no mixed content) and enforces signed URLs so a user's PDF cannot be opened by others. |
| RDS PostgreSQL | Portfolios, holdings, prices, snapshots, alerts and jobs are relational (see below). |
| Lambda (S3 events, API Gateway) | CSV import and price ingest run only when a file arrives; the public market card needs no server. Paying per invocation fits this bursty, event-driven work. |
| SQS + DLQ | Monte Carlo (thousands of simulations), all-scenario stress runs, PDF reports and the nightly recompute take seconds to minutes; queuing them keeps API responses fast, absorbs bursts and isolates failures (dead-letter queue after 3 attempts). |
| SNS | Users opt in to email alerts when a risk limit is breached (per-user filter policy); operators receive CloudWatch alarm emails. |
| Cognito | Investors' portfolios are private, so sign-up, email verification and sign-in are needed; Cognito provides them (PKCE, hosted pages) without hand-rolled auth. |
| IAM | One role per component with explicit actions and exact ARNs, so a compromised Lambda or server can only touch its own resources. |
| CloudWatch + Budgets | Dashboards and 12 alarms show health, latency, errors, queue depth and ingest freshness; the $50 budget (alerts at 50/80/100%, set on day one) keeps the project inside the credit. |
| SageMaker | Price forecasting is a numeric learning problem on RiskLens's own price history (see section 7). |
| Bedrock | Investors describe scenarios in words ("oil falls 20% and the rupee slides 10%"); an LLM turns them into validated numeric shocks and explains results in plain language. |

**Why relational (RDS PostgreSQL) and not DynamoDB.** The data is highly relational: users own portfolios, portfolios hold assets, assets have daily prices, limits belong to portfolios and alert events to limits, with foreign keys and cascading deletes (deleting an account removes everything it owns in one statement). The core query is analytical: load a holdings x dates price matrix for a date range, join to asset sectors, and aggregate; plus ad-hoc joins for admin and reports. SQL joins, range scans on `(asset_id, date)`, `ON CONFLICT` upserts for idempotent ingest, and transactions fit this directly. In DynamoDB each of these access patterns would need its own denormalized table or index and application-side joins. The data is small (about 50,000 price rows), so a single `db.t4g.micro` handles it; single-AZ was chosen for budget, as the brief allows.

**Versioning and lifecycle rules (and why).** All four buckets have versioning and public access blocked. Uploads bucket: holdings CSVs are only needed until the import Lambda has read them, so objects **expire after 7 days**, old versions after 1 day and incomplete uploads after 1 day: no stale personal data and no storage cost. Reports bucket: PDFs are read soon after creation and rarely afterwards, so they move to **Standard-IA after 30 days and Glacier after 90 days**; old versions expire after 30 days. Data bucket: raw scraped pages under `raw/` are kept for audit but almost never read, so they move to **Standard-IA after 30 days**; old versions expire after 30 days, while the cleaned price files stay in Standard because ingest and retraining read them.

**SageMaker training.** The brief asks for training and deployment on SageMaker. Training jobs were attempted on seven instance types (`ml.m5.large`, `ml.m5.xlarge`, `ml.c5.xlarge`, `ml.m4.xlarge`, `ml.c4.xlarge`, `ml.m6i.large`, `ml.c5.2xlarge`); every attempt returned `ResourceLimitExceeded` with an account quota of 0 instances, because this free-plan account cannot run SageMaker training jobs. `ml/train.py` therefore trains the identical built-in-compatible XGBoost model (same hyperparameters, `xgboost==1.7.6` matching the 1.7-1 container) locally and the artifact is deployed to the SageMaker serverless endpoint `risklens-forecast`, which the app calls nightly and on demand; the endpoint's predictions match the local model exactly. The same script launches the SageMaker training job unchanged once the quota is raised.

### Working components (console screenshots, 7 Nov 2026; account IDs blacked out)

![Phase 1 - custom VPC 10.20.0.0/16: public, app (private) and db (isolated) subnets in two Availability Zones; the 172.31.x subnets belong to the unused default VPC](screenshots/subnets.png)

![Phase 2 - Auto Scaling group risklens-asg: desired 2, limits 2-4, t3.micro launch template, private app subnets in us-east-1a and us-east-1b](screenshots/asg-config.png)

![Phase 3 - S3 data bucket: Block Public Access on and a bucket policy denying any non-TLS request](screenshots/s3-bucket-policy.png)

![Phase 4 - RDS PostgreSQL db.t4g.micro, available, internet access gateway disabled (no public access)](screenshots/rds.png)

![Phase 5 - the five Lambda functions (Python 3.12)](screenshots/lambdas.png)

## 3. Key design decisions (with the reason)
- NAT instance instead of NAT Gateway; t3.micro / db.t4g.micro; serverless inference: all chosen for the $50 cap.
- This Free Tier account only allows Free-Tier instance types, so the NAT is t4g.micro (t4g.nano was rejected at apply time).
- CloudFront fronts the API so the HTTPS site never calls an HTTP API (mixed content); SPA routing uses a CloudFront Function instead of 403/404 rewriting, which would also have rewritten API errors.
- Lambda concurrency: the account limit is 10, so SQS `maximum_concurrency = 3` replaces reserved concurrency.
- Corporate-action guard: one-day stock moves beyond +/-11% are flagged `suspect` and excluded (no split/bonus adjustment; known limitation).
- AI model: Amazon Nova 2 Lite primary with Nova Lite fallback. Claude Haiku 4.5 was the first choice but was dropped: it intermittently refused on this account and the Anthropic use-case form stayed open; Nova works reliably.
- **Edge-fetch finding:** PSX refuses requests from AWS IP addresses, so the deployed `price-fetcher` Lambda is blocked. The daily fetch therefore runs from the operator's laptop (`scripts/fetch_daily.py`, cron 17:30/19:30/21:30 PKT Mon-Fri) and uploads the normalized CSV to S3, which triggers ingest and the nightly job. While the stack is paused the file is parked under `pending/daily/` and `make resume` moves it in. The Lambda stays in the architecture but its schedule is kept DISABLED. This is a real limit of a cloud-only design and is stated openly.
- Forecasting: XGBoost trained from the project's own price history, served from a SageMaker serverless endpoint (bills per request).

- **DNS (Route 53):** Route 53 domain registration is refused on this account ("Free Tier accounts are not supported for this service"), and a ClouDNS free zone refused NS delegation, so the free domain `risklens.dpdns.org` (DigitalPlat) was registered and its nameservers pointed at a Route 53 hosted zone. Route 53 resolves `app.` (alias to CloudFront) and `api.` (alias to the ALB); an ACM certificate (DNS-validated in Route 53) gives HTTPS on both, the ALB redirects HTTP to HTTPS, and CloudFront reaches the API over HTTPS. Cognito accepts sign-in from the new name.

## 4. Build process and verification
- Infrastructure is Terraform (modules under `infra/modules`), applied in bolts, each after an in-session approval of the plan.
- Automated tests: 65 passing, ruff clean.
- Integration review on AWS: `scripts/integration_check.py` passes 27/27 end-to-end checks through CloudFront on the real dataset, including the forecast routes.
- Features added after the first integration review: Cognito managed login v2 with dark branding and self sign-up; alert opt-in always re-subscribes the current email, with subscription status and a resend button; delete account; the 7-page PDF report with charts; the dark trading-terminal UI. Fixes found in use: S3 CORS allowed only localhost so browser CSV uploads failed (fixed); the Nova 2 Lite IAM ARNs were applied after the model ID so calls silently fell back (fixed and verified in CloudWatch).
- Instance failure test (earlier): one instance terminated, replacement healthy in 138 s with one failed health check of seven.

## 5. Scaling demo (bolt 12): PASS (7 Nov 2026, 08:02-08:13 UTC)
Load: `make drill-load` (Locust, 60 users, 5/s spawn, 10 min, via CloudFront `POST /api/v1/loadtest/burn`, key from SSM).
Criteria (SPEC s15/s17): ASG CPU > 50%, scale-out to 3-4 instances, scale-in after cooldown, no 5xx burst.
| Metric | Result |
|---|---|
| Locust requests / failures / p95 | 20,972 / 14 (0.07%, ALB 502s while new instances registered) / 3.5 s |
| Peak ASG average CPU | 98.4% (alarm `risklens-asg-cpu-high` went ALARM 13:11, OK 13:13 PKT) |
| Desired capacity peak, time to scale out | 4 (2 instances launched together at 08:09:38 UTC, about 7 min into the test) |
| Scale-in observed | yes: desired 4 -> 3 at 08:31 UTC, then back to 2 |
| ALB TargetResponseTime p95 peak, target 5xx | 3.9 s, 0 target 5xx |

![RiskLens CloudWatch dashboard during the load test: ASG average CPU peaks at 98.4%, ALB requests near 3k/min, 0 target 5xx (times in UTC; the test ran 08:02-08:13 UTC = 13:02-13:13 PKT)](screenshots/load-test-dashboard.png)

![Auto Scaling group metrics: desired, in-service and total instances rise from 2 to 4 during the load test and return to 2 (UTC)](screenshots/asg-scaling.png)

![CloudWatch alarms (14: 12 from Terraform + 2 target-tracking): the AlarmHigh scale-out and AlarmLow scale-in alarms and the CPU, DLQ and Lambda error alarms](screenshots/cloudwatch-alarms.png)

## 6. Failure drills
- **DLQ (bolt 7)**: PASS. A poison message (unknown job type) was sent to the jobs queue at 12:39 PKT; the worker failed it on each receive, and after 3 receives (30-minute visibility timeout) it moved to the DLQ at 14:09; the `risklens-dlq-not-empty` alarm went to ALARM at 14:11 and emailed the ops address; the DLQ was then purged (14:12). Six stale messages from the earlier pandas-layer crash were purged before the drill.
- **Crash day (bolt 12)**: synthetic -9% day on test date 2030-01-02 (below the 11% suspect guard) -> ingest -> nightly. Result: upload to nightly done in about 24 s; 19 price rows, no suspect flags, regime and 4 snapshots written; cleanup removed only that date (real last date still 2026-11-06). No new alert row: the same limits had already alerted 40 minutes earlier in the integration check and alerts are de-duplicated for 24 h by design. The alert email path itself is proven by integration check 22 and the email received.
- **Instance failure**: one app instance was terminated; the ALB routed around it and the ASG had a healthy replacement in 138 s (one failed health check of seven).

## 7. ML evaluation
XGBoost (built-in SageMaker container 1.7-1) on a SageMaker **serverless endpoint** `risklens-forecast`, horizons 5 and 21 days with a 10-90 band. Honest **walk-forward** evaluation: 13 monthly folds over 2025-11-06..2026-11-06; each fold trains only on rows whose 21-day target closes before the scored month; bands and shrinkage are fitted on earlier folds only. 56 variants were compared (training windows of 3, 4, 6, 12 months and full history, recency weights, a regularized model, a short-memory feature set, with and without shrinkage). The user's idea of a 3-4 month window was tested: on its own it was about 20% worse than the no-change baseline (too few rows, overfitting); a 6-month window with predictions shrunk to 22% of their raw size scored best and is in production (`xgb-v2`).
| Horizon | Model MAE | No-change MAE | Mean-drift MAE | Direction accuracy | Band coverage (target ~80%) |
|---|---|---|---|---|---|
| 5 days | 0.0286 | 0.0283 | 0.0286 | 51.6% | 83.7% |
| 21 days | 0.0616 | 0.0623 | 0.0640 | 62.6% | 88.7% |
Honest reading: the model is roughly equal to "price stays the same"; 21-day direction accuracy (62.6%) is the one visible signal, and since the winner was picked from 56 variants scored on the same months even that is optimistic. Bands are slightly wide (84-89% coverage for an 80% band).
Training: the SageMaker training job was attempted but the account's `ml.m5.large for training job usage` quota is 0 (free plan), so the same script trained the model locally with identical hyperparameters and the artifact was deployed to the serverless endpoint; the endpoint's 36 predictions match the local model exactly. The Backtest page only offers dates whose 21-day outcome ends before the production training window (2025-11-06..2026-04-03), so every backtest shown is out-of-sample. Kupiec VaR backtest on real data: 29 breaches (integration check 10).

## 8. Cost
Approximate us-east-1 on-demand list prices if everything ran 24/7 (check against the AWS Pricing Calculator before submitting):

| Item | Price | Per month (730 h) |
|---|---|---|
| ALB | $0.0225/h + LCU | ~$17 |
| EC2 t3.micro x2 (app) | $0.0104/h each | ~$15 |
| RDS db.t4g.micro single-AZ + 20 GB gp3 | $0.016/h + $0.115/GB | ~$14 |
| NAT instance t4g.micro | $0.0084/h | ~$6 |
| Public IPv4 addresses (ALB x2, NAT) | $0.005/h each | ~$11 |
| Lambda, SQS, SNS, S3, CloudFront, CloudWatch | within free tier at this volume | ~$0-1 |
| Bedrock Nova 2 Lite, SageMaker serverless | per token / per ms of inference | cents |
| **Total if always on** | | **~$63** |

Because `make pause` stops the app servers, RDS and NAT between sessions, real spend is a small fraction of that. Spend to date (7 Nov 2026): **$0.22** month-to-date, forecast $0.22 for the month, budget status OK against the $50 budget; $179.78 of free-plan credits remain. Most of it is the ALB, then VPC public IPv4, RDS and EC2.

![Billing and Cost Management dashboard, 7 Nov 2026](screenshots/budget-dashboard.png)

![Cost and usage with credits remaining, 7 Nov 2026](screenshots/cost-and-usage.png)
Running cost while up is about $0.06/h for NAT + RDS + ALB; `make pause` removes most of it (ALB and public IPv4 still bill about $0.03/h).

## 9. AI-DLC evidence
`AI-DLC-LOG.md` (one entry per bolt), commits by phase (`inception/construction/operations`), `docs/bolts/`. Incidents recorded in the log:
a Terraform plan file committed by mistake (no credentials; ignored afterwards), ASG service-linked role propagation delay, a stale state lock after an interrupted apply
(cleared with `force-unlock` after confirming no run), pg8000/scramp version mismatch and a worker segfault inside the AWS SDK for pandas layer (both found only on AWS),
a multi-column long-gap masking bug in the risk engine, a price-fetcher S3 permission, PSX blocking AWS IPs, Bedrock model access.
Changes the user made to AI proposals (budget $50, apply-after-approval rule, history left as-is) are in the log.

## 10. Known limitations
No corporate-action adjustment (flag and exclude); the domain is a free DigitalPlat name (Route 53 domain registration is not available on this account); RDS TLS is encrypted but the CA is not verified;
the `ingest-missing` alarm uses a 2-day window so weekends can trigger it; the price fetch depends on an operator laptop; single-AZ RDS.
Operations: `docs/RUNBOOK.md`.

## 11. Teardown
Steps from docs/SPEC.md section 19 (disable schedule, force_destroy buckets, `terraform destroy`, check leftovers, destroy bootstrap last, delete deployer user);
after grading, the stack will be torn down following these steps and a final cleanup screenshot added (Tag Editor `Project=risklens` returns nothing).
