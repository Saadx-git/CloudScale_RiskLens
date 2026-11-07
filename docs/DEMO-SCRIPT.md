# Demo script (about 7.5 minutes)

Before recording: `make resume`, wait for 2 healthy targets, load the real price history, run `make nightly`, open the CloudWatch dashboard.
Use the CloudFront address (https://<id>.cloudfront.net) or the custom domain. Blur account IDs and emails.

| Time | Do | Say / prove |
|---|---|---|
| 0:00 | Show docs/architecture.png | Problem, services, two AZs |
| 0:40 | Landing page market card; sign up; create portfolio; upload `docs/samples/holdings-diversified.csv` (first show `holdings-with-errors.csv`: unknown ticker, negative quantity, duplicate and non-numeric rows are reported with reasons) | CloudFront, API Gateway + Lambda, Cognito, S3 -> Lambda, RDS |
| 1:30 | Risk dashboard: KPIs, donut toggle, weight vs risk, heatmap, drawdown, VaR history, regime badge | EC2/ALB, risk engine |
| 2:30 | Stress presets, custom sliders, what-if "Rupee falls 25% and KSE drops 10%", Explain my risk | Bedrock |
| 3:20 | Forecast page (`/portfolios/<id>/forecast`: per-asset ranges, fan chart for a 5 and 21 day horizon, model vs both baselines, band coverage); Backtest page (`/backtest`: pick a past date, forecast vs realized; Kupiec VaR verdict) | SageMaker serverless endpoint, honest evaluation |
| 4:10 | Run Monte Carlo and PDF report; email; signed download link | SQS, Lambda, SNS, CloudFront signed URL |
| 4:50 | Admin page: ingest runs; S3 raw files; EventBridge schedule | EventBridge, Lambda, S3 |
| 5:30 | `make drill-load` (Locust 60 users, 10 min; or show the recorded run); show CPU, ASG 2 -> 4; terminate an instance; ALB keeps serving | ASG, ALB, CloudWatch |
| 6:40 | `make drill-crash` (crash day on test date 2030-01-02, cleans itself up; do not use bare `simulate_day.py --upload`, its default date is tomorrow and would collide with real data); alert email; alarm email; Budget + Cost Explorer; git log + AI-DLC-LOG | SNS, Budgets, AI-DLC |
After recording: `make pause`.

## Sample CSVs (docs/samples/)
- `holdings-diversified.csv`: a spread across the 15 stocks; use for the main dashboard and stress demo.
- `holdings-concentrated.csv`: OGDC/PPL heavy; shows the concentration KPI (HHI), risk contribution vs weight and a limit alert. Good for the alert and Monte Carlo segments.
- `holdings-with-errors.csv`: has an unknown ticker (XYZ), a negative quantity, a duplicate HBL and a non-numeric quantity; shows validation feedback instead of a failed upload.
Order for the recording: errors file first (10 s), then diversified; load concentrated for the alert/forecast comparison.
Also keep ready: DLQ drill result (`make drill-dlq ARGS="--fast --purge"`) if the video includes the failure scenario.
