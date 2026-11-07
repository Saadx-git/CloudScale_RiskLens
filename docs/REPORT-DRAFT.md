# RiskLens: project report (draft)

CS-4075 CloudScale semester project, solo build. Items marked **TODO** are not yet verified or measured; do not present them as results.
Account IDs, emails and ARNs must be blurred in all screenshots.

## 1. Description
RiskLens is a portfolio risk and forecast lab for Pakistani retail investors. Users enter PSX holdings (form or CSV); the platform computes
volatility, Sharpe, beta, drawdown, VaR (historical and Monte Carlo), runs stress scenarios (presets, sliders and plain-language what-ifs),
forecasts price ranges, backtests how the numbers held up (Kupiec VaR test and forecast-vs-realized), and emails limit alerts.
Prices refresh daily from PSX Market Watch. Output is analytical, not investment advice.
Architecture: `docs/architecture.png` (guide: `docs/ARCHITECTURE.html`). Live site: the CloudFront address (no custom domain; see section 3).

Data: real dataset of 46,322 rows, 2017-01-02 to 2026-11-06, 19 series, 0 rejected rows; 16 corporate-action days are flagged `suspect`
(one-day stock moves beyond +/-11%) and excluded rather than adjusted.

## 2. Service justification (one line each; screenshot per phase)
| Phase | Service and how RiskLens uses it | Evidence to capture |
|---|---|---|
| 1 Networking | VPC 10.20.0.0/16, 6 subnets in 2 AZs, IGW, NAT *instance* (cost), S3 gateway endpoint, 5 SG-to-SG security groups, no SSH (SSM only) | subnets, route tables (`rt-db` has no default route), SG list |
| 2 Compute | EC2 Auto Scaling (t3.micro, 2-4, CPU target 50%) behind an ALB; FastAPI + numpy/pandas risk engine | ASG scaling graph, target health |
| 3 Storage + CDN | 4 S3 buckets (versioning, lifecycle, TLS-only, public access blocked), CloudFront (site, `/api/*`, signed `/reports/*`) | bucket lifecycle, distribution |
| 4 Data | RDS PostgreSQL 16 (db.t4g.micro, private, encrypted, SSL enforced, single AZ) | RDS details, parameter group |
| 5 Serverless | 5 Lambdas: price-fetcher, prices-ingest, csv-ingest, analysis-worker, market-api (+ HTTP API with throttling) | function list, a CloudWatch invocation |
| 6 Messaging | SQS jobs queue + DLQ (maxReceiveCount 3), SNS for user alerts and ops alarms | queue config, DLQ drill, alert email |
| 7 Identity | Cognito (PKCE, `admin` group), 9 least-privilege IAM roles, no wildcard actions, no AdministratorAccess | user pool, role policy |
| 8 Monitoring/Cost | CloudWatch dashboard + 12 alarms (counted with `describe-alarms`), AWS Budget $50 with 50/80/100% alerts, `make pause`/`resume` | dashboard, alarms, dated budget screenshot |
| 9 Version control | Private GitHub repo, one commit per step, `AI-DLC-LOG.md` | git log, log file |
| 10 AI/ML | Bedrock Amazon Nova 2 Lite (`us.amazon.nova-2-lite-v1:0`, Nova Lite fallback) for what-if parsing and the narrative; SageMaker XGBoost for forecasting | what-if run, evaluation table |

SageMaker vs Bedrock: SageMaker learns numeric patterns from RiskLens's own price history; Bedrock turns language into structured shocks and
explains results. Every number shown to users comes from the risk engine or the forecast model, never from the LLM.

## 3. Key design decisions (with the reason)
- NAT instance instead of NAT Gateway; t3.micro / db.t4g.micro; serverless inference: all chosen for the $50 cap.
- This Free Tier account only allows Free-Tier instance types, so the NAT is t4g.micro (t4g.nano was rejected at apply time).
- CloudFront fronts the API so the HTTPS site never calls an HTTP API (mixed content) and no custom domain is required; SPA routing uses a CloudFront Function instead of 403/404 rewriting, which would also have rewritten API errors.
- Lambda concurrency: the account limit is 10, so SQS `maximum_concurrency = 3` replaces reserved concurrency.
- Corporate-action guard: one-day stock moves beyond +/-11% are flagged `suspect` and excluded (no split/bonus adjustment; known limitation).
- AI model: Amazon Nova 2 Lite primary with Nova Lite fallback. Claude Haiku 4.5 was the first choice but was dropped: it intermittently refused on this account and the Anthropic use-case form stayed open; Nova works reliably.
- **Edge-fetch finding:** PSX refuses requests from AWS IP addresses, so the deployed `price-fetcher` Lambda is blocked. The daily fetch therefore runs from the operator's laptop (`scripts/fetch_daily.py`, cron 17:30/19:30/21:30 PKT Mon-Fri) and uploads the normalized CSV to S3, which triggers ingest and the nightly job. While the stack is paused the file is parked under `pending/daily/` and `make resume` moves it in. The Lambda stays in the architecture but its schedule is kept DISABLED. This is a real limit of a cloud-only design and is stated openly.
- Forecasting: XGBoost trained from the project's own price history, served from a SageMaker serverless endpoint (bills per request).

## 4. Build process and verification
- Infrastructure is Terraform (modules under `infra/modules`), applied in bolts, each after an in-session approval of the plan.
- Automated tests: 47 at last count (13 risk-engine, 11 API, 23 Lambda) [TODO: re-run `make test` and update before submitting].
- Integration review on AWS: `scripts/integration_check.py` passes 24/24 end-to-end checks through CloudFront on the real dataset.
- Instance failure test (earlier): one instance terminated, replacement healthy in 138 s with one failed health check of seven.

## 5. Scaling demo (bolt 12) [TODO: run `make drill-load`]
Load: `make drill-load` (Locust, 60 users, 5/s spawn, 10 min, via CloudFront `POST /api/v1/loadtest/burn`, key from SSM).
Criteria (SPEC s15/s17): ASG CPU > 50%, scale-out to 3-4 instances, scale-in after cooldown, no 5xx burst.
| Metric | Result |
|---|---|
| Locust requests / failures / p95 | TODO |
| Peak ASG average CPU | TODO |
| Desired capacity peak, time to scale out | TODO |
| Scale-in observed (desired back to 2) | TODO |
| ALB TargetResponseTime p95 peak, target 5xx | TODO |
Screenshots TODO: CPU climbing, ASG scale-out and scale-in, dashboard for the same window.

## 6. Failure drills
- **DLQ (bolt 7)** [TODO: `make drill-dlq ARGS="--fast --purge"`]: poison message -> jobs queue -> DLQ after 3 receives -> `risklens-dlq-not-empty` alarm and email. Result: TODO. Note: when this draft was written the DLQ already held 6 messages and the alarm was in ALARM (from failures during the integration review); inspect and clear them first and state their cause here (TODO).
- **Crash day (bolt 12)** [TODO: `make drill-crash`]: synthetic -9% day on test date 2030-01-02 (below the 11% suspect guard) -> ingest -> nightly -> alert email, then exact-date cleanup. Result: TODO (time to nightly done, snapshots written, alert_events row, email screenshot, cleanup PASS).
- **Service stopped on one instance mid-load** (ALB routes around it): TODO.

## 7. ML evaluation [TODO: results pending]
SageMaker XGBoost, horizons 5 and 21 days with a 10-90 band, compared with "price stays the same" and mean-drift baselines on a held-out window.
| Horizon | Model MAE | No-change MAE | Mean-drift MAE | Direction accuracy | Band coverage (target ~80%) |
|---|---|---|---|---|---|
| 5 days | TODO | TODO | TODO | TODO | TODO |
| 21 days | TODO | TODO | TODO | TODO | TODO |
Also TODO: training job screenshot, endpoint InService, nightly writes 36 forecast rows, a backtest for a validation-window date, Kupiec VaR backtest on real data.
Report honestly if the model only slightly beats the baselines.

## 8. Cost
TODO: Pricing Calculator table (look up prices yourself) for NAT t4g.micro, EC2 t3.micro x2, ALB, RDS db.t4g.micro + 20 GB gp3, CloudFront, Lambda, SQS/SNS,
CloudWatch, Bedrock tokens, SageMaker serverless. Spend to date (7 Nov 2026): **$0.22** month-to-date, forecast $0.22 for the month, budget status OK against the $50 budget; $179.78 of free-plan credits remain. Most of it is the ALB, then VPC public IPv4, RDS and EC2.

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
No corporate-action adjustment (flag and exclude); no custom domain, and CloudFront-to-ALB is HTTP; RDS TLS is encrypted but the CA is not verified;
the `ingest-missing` alarm uses a 2-day window so weekends can trigger it; the price fetch depends on an operator laptop; single-AZ RDS.
Operations: `docs/RUNBOOK.md`.

## 11. Teardown
Steps from docs/SPEC.md section 19 (disable schedule, force_destroy buckets, `terraform destroy`, check leftovers, destroy bootstrap last, delete deployer user);
final cleanup screenshot (Tag Editor `Project=risklens` returns nothing). TODO after grading.
