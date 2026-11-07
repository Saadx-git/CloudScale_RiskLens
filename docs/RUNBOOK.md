# RiskLens operator runbook

Region us-east-1, CLI profile `risklens`. Site: https://d32ly73nf0mk2u.cloudfront.net. Run from the repo root.

## Pause and resume
- `make pause` (scripts/pause.sh): disables the price-fetch schedule, ASG to 0, stops RDS and the NAT instance. ALB and public IPv4 still bill (about $0.03/h).
- `make resume` (scripts/resume.sh): starts NAT and RDS, waits for RDS (about 5 min), moves `pending/daily/*` into `prices/daily/` (this triggers ingest + nightly), ASG to 2 (about 4 min to healthy), and **re-enables the schedule**.
  The PSX fetch from AWS does not work (PSX refuses AWS IPs), so after every resume run `python3 scripts/schedule_state.py DISABLED`.
- **RDS 7-day auto-restart:** AWS restarts a stopped RDS instance after 7 days. If the project stays paused longer than that, RDS (and its cost) comes back on its own; stop it again with `aws rds stop-db-instance --db-instance-identifier risklens-db --profile risklens`, or re-run `make pause`.

## Daily price fetch (laptop)
PSX refuses AWS addresses, so `scripts/fetch_daily.py` runs on the operator's laptop. Cron, Mon-Fri, PKT: 17:30, 19:30, 21:30 (retries; a day already loaded is skipped).
Example: `30 17,19,21 * * 1-5 cd /path/to/repo && .venv/bin/python scripts/fetch_daily.py` (laptop clock must be PKT or adjust hours).
While the stack is paused (RDS down) the file is parked at `s3://risklens-data-<acct>/pending/daily/<date>.csv`; `make resume` moves it into `prices/daily/` so it loads. Check Admin page > ingest runs, or `aws s3 ls s3://risklens-data-<acct>/pending/daily/`.

## Deploy
- Backend release: `make release-backend` -> upload `dist/backend-<sha>.zip` to `s3://risklens-data-<acct>/releases/` -> set `release_key` in `infra/envs/dev/terraform.tfvars` -> `terraform plan -out=tfplan`, review, apply (instance refresh rolls the ASG).
- Lambdas: `make build-lambdas`, then plan/apply the same way (the lambdas module picks up the new zips).
- Frontend: `make deploy-frontend` (npm ci + build, S3 sync, CloudFront invalidation; `config.json` is Terraform-owned).
- Migrations run on instance boot under an advisory lock.

## Drills (acceptance tests, bolt 12)
All take `ARGS=--dry-run` to preview. Each prints PASS/FAIL plus evidence for the report. Resume first, then pause/disable the schedule when done.
- `make drill-load`: Locust 60 users, 10 min via CloudFront (needs `.venv/bin/pip install locust`; reads SSM `/risklens/loadtest/key`). Add `ARGS="--wait-scale-in 25"` to also prove scale-in. Screenshot the dashboard for the same window.
- `make drill-dlq`: poison message -> DLQ -> `risklens-dlq-not-empty`. The jobs queue visibility timeout is 1800 s, so natively it takes about 90 min; `ARGS="--fast --purge"` takes seconds and removes only the drill message. The DLQ must be empty first.
- `make drill-crash`: synthetic crash day on test date 2030-01-02 (a -9 % day, below the 11 % suspect guard), checks ingest -> nightly -> alert, then deletes exactly that date. Needs an active alert limit that a 9 % fall breaches. `ARGS="--keep"` then `ARGS="--cleanup-only"` if you want screenshots first. Do not run it while the stack holds only a few real days.

## Alarms (SNS `risklens-ops-alarms`, email) and first response
| Alarm | Fires when | First response |
|---|---|---|
| `risklens-asg-cpu-high` | ASG avg CPU > 75 % for 2 min | Expected during the load test. Otherwise check ALB request count, then ASG activity; scaling should add instances at 50 %. |
| `risklens-alb-5xx` | target 5xx > 5 in 5 min | `/risklens/backend` log group for tracebacks; `curl /api/v1/healthz`; usually RDS down/starting or a bad release (roll back `release_key`). |
| `risklens-alb-unhealthy` | UnHealthyHostCount >= 1 for 2 min | Target group health reasons; instance status in ASG (it self-replaces, measured 138 s). Fires briefly after resume/deploys. |
| `risklens-lambda-errors-<name>` (x5: price-fetcher, prices-ingest, csv-ingest, analysis-worker, market-api) | any error in 5 min | CloudWatch logs of that function. price-fetcher errors are expected if its schedule is ENABLED (PSX blocks AWS): disable the schedule. prices-ingest/analysis-worker errors with RDS stopped: resume RDS. |
| `risklens-dlq-not-empty` | any message in the DLQ | A job failed 3 times. Peek the message in the SQS console, read the analysis-worker log for the error, fix, then redrive (SQS console "Start DLQ redrive") or delete. Poison/unknown job ids: just delete. |
| `risklens-ingest-missing` | no `ok` ingest in 2 days (missing data = breaching) | Weekend/holiday gaps can trigger it. Otherwise run `scripts/fetch_daily.py` by hand and check Admin > ingest runs. Not meaningful while paused. |
| `risklens-rds-cpu` | RDS CPU > 80 % for 5 min | Check for a stuck query/job (`jobs` table), the nightly run, or the load test. |
| `risklens-rds-storage` | free storage < 2 GB | 20 GB gp3 only: look at table growth (`prices`, `risk_snapshots`), extend storage in Terraform. |

Alarms sitting in INSUFFICIENT_DATA while paused is normal.

## Other facts
- Cognito CLI hangs on the dev machine; use boto3 for cognito-idp calls. Never run terraform destroy/import/state rm outside the teardown in docs/SPEC.md section 19.
