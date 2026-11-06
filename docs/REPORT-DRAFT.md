# RiskLens: project report (draft skeleton)

Fill the bracketed items with screenshots and numbers as they are captured. Account IDs, emails and ARNs must be blurred.

## 1. Description
RiskLens is a portfolio risk and forecast lab for Pakistani retail investors. Users enter PSX holdings; the platform computes volatility,
Sharpe, beta, drawdown, VaR (historical and Monte Carlo), runs stress scenarios (including plain-language what-ifs), forecasts price ranges,
backtests how the numbers held up, and emails alerts. Prices refresh daily from PSX Market Watch. Output is analytical, not investment advice.
Architecture: `docs/architecture.png`.

## 2. Service justification (one line each; screenshot per phase)
| Phase | Service and how RiskLens uses it | Evidence to capture |
|---|---|---|
| 1 Networking | VPC 10.20.0.0/16, 6 subnets in 2 AZs, IGW, NAT *instance* (cost), S3 gateway endpoint, 5 SG-to-SG security groups, no SSH | subnets, route tables, SG list |
| 2 Compute | EC2 Auto Scaling (t3.micro, 2-4, CPU target 50%) behind an ALB; FastAPI + risk engine | ASG scaling graph, target health |
| 3 Storage + CDN | 4 S3 buckets (versioning, lifecycle, TLS-only, OAC), CloudFront (site, /api/*, signed /reports/*) | bucket lifecycle, distribution |
| 4 Data | RDS PostgreSQL 16 (private, encrypted, SSL-only) | RDS details, parameter group |
| 5 Serverless | 5 Lambdas: price-fetcher, prices-ingest, csv-ingest, analysis-worker, market-api (+ HTTP API) | function list, a CloudWatch invocation |
| 6 Messaging | SQS + DLQ for jobs, SNS for user alerts and ops alarms | queue config, DLQ test, alert email |
| 7 Identity | Cognito (PKCE, admin group), 9 least-privilege IAM roles, no wildcard actions | user pool, role policy |
| 8 DNS/Monitoring/Cost | CloudFront domain (Route 53 if a domain is added), CloudWatch dashboard + 14 alarms, Budgets $50 | dashboard, alarms, budget with date |
| 9 Version control | Private GitHub repo, one commit per step, AI-DLC-LOG.md | git log, log file |
| 10 AI/ML | Bedrock (Haiku 4.5, Nova Lite fallback) for what-if and narrative; SageMaker XGBoost forecast [pending dataset] | what-if run, evaluation table |

SageMaker vs Bedrock: SageMaker learns numeric patterns from RiskLens's own price history; Bedrock turns language into structured shocks and
explains results. Every number shown to users comes from the risk engine or the forecast model, never from the LLM.

## 3. Key design decisions (with the reason)
- NAT instance instead of NAT Gateway; t3.micro/db.t4g.micro; serverless inference: all chosen for the $50 cap.
- Free Tier account only allows Free-Tier instance types, so the NAT is t4g.micro (not nano).
- CloudFront fronts the API so the HTTPS site never calls an HTTP API (mixed content) and no custom domain is required.
- Lambda concurrency: account limit is 10, so SQS `maximum_concurrency = 3` replaces reserved concurrency.
- Corporate-action guard: one-day stock moves beyond +/-11% are flagged `suspect` and excluded (no split/bonus adjustment; known limitation).
- Bedrock model fallback: Haiku 4.5 primary, Nova Lite if the account cannot use it.

## 4. Scaling demo
Load: `locust -f scripts/loadtest/locustfile.py --host http://<alb> -u 60 -r 5 -t 10m`. Evidence: ASG CPU graph, desired/in-service 2 -> 3-4 -> back,
ALB response times. Failure test: terminate one instance (measured replacement healthy in 138 s, one failed health check of seven).

## 5. ML evaluation [pending dataset]
Model vs "price stays the same" and mean-drift baselines: MAE, RMSE, direction accuracy, 10-90 band coverage, per horizon (5 and 21 days).
Report honestly if the model only slightly beats the baselines.

## 6. Cost
Pricing Calculator table for: NAT t4g.micro, EC2 t3.micro x2, ALB, RDS db.t4g.micro + 20 GB gp3, CloudFront, Lambda, SQS/SNS, CloudWatch,
Bedrock tokens, SageMaker serverless. Cost Explorer graph filtered on tag Project=risklens. Pause/resume used between sessions.

## 7. AI-DLC evidence
`AI-DLC-LOG.md`, commit history by step, incidents recorded in the log (plan file committed by mistake, ASG service-linked role delay, stale state
lock, pg8000/scramp version mismatch caught by the integration check, Bedrock use-case form).

## 8. Teardown
Steps from docs/SPEC.md section 19; final cleanup screenshot (Tag Editor search Project=risklens returns nothing).
