# Demo script (about 7.5 minutes)

Before recording: `make resume`, wait for 2 healthy targets, load the real price history, run `make nightly`, open the CloudWatch dashboard.
Use the CloudFront address (https://<id>.cloudfront.net) or the custom domain. Blur account IDs and emails.

| Time | Do | Say / prove |
|---|---|---|
| 0:00 | Show docs/architecture.png | Problem, services, two AZs |
| 0:40 | Landing page market card; sign up; create portfolio; upload `holdings-sample.csv` | CloudFront, API Gateway + Lambda, Cognito, S3 -> Lambda, RDS |
| 1:30 | Risk dashboard: KPIs, donut toggle, weight vs risk, heatmap, drawdown, VaR history, regime badge | EC2/ALB, risk engine |
| 2:30 | Stress presets, custom sliders, what-if "Rupee falls 25% and KSE drops 10%", Explain my risk | Bedrock |
| 3:20 | Forecast page, Backtest page (forecast vs actual, Kupiec verdict) | SageMaker |
| 4:10 | Run Monte Carlo and PDF report; email; signed download link | SQS, Lambda, SNS, CloudFront signed URL |
| 4:50 | Admin page: ingest runs; S3 raw files; EventBridge schedule | EventBridge, Lambda, S3 |
| 5:30 | `locust ... -u 60 -t 10m`; show CPU, ASG 2 -> 4; terminate an instance; ALB keeps serving | ASG, ALB, CloudWatch |
| 6:40 | `python3 scripts/simulate_day.py --upload`; alert email; alarm email; Budget + Cost Explorer; git log + AI-DLC-LOG | SNS, Budgets, AI-DLC |
After recording: `make pause`.
