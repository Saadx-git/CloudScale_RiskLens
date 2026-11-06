"""Demo helper: write a 'crash day' prices file so the nightly job fires an alert email.
Usage: python3 scripts/simulate_day.py [--upload] [--drop 9] [--date YYYY-MM-DD]
Without --upload it only writes the CSV to ./simulated-<date>.csv. With --upload it puts it at
s3://risklens-data-<acct>/prices/manual/<date>.csv, which triggers prices-ingest and then the nightly job.
Requires prices already loaded (it applies the drop to the last stored close of each asset)."""
import argparse
import csv
import datetime as dt
import io
import sys

import boto3

p = argparse.ArgumentParser()
p.add_argument("--upload", action="store_true")
p.add_argument("--drop", type=float, default=9.0, help="percent fall for stocks and the KSE-100 (keep below 11 to avoid the corporate-action flag)")
p.add_argument("--date", default=None)
a = p.parse_args()

s = boto3.Session(profile_name="risklens", region_name="us-east-1")
acct = s.client("sts").get_caller_identity()["Account"]
bucket = f"risklens-data-{acct}"
day = a.date or (dt.date.today() + dt.timedelta(days=1)).isoformat()

# last closes come from the latest daily/backfill file the caller exported, or from RDS via the API; simplest portable
# source here is the previous CSV in S3 (prices/daily/ or prices/manual/), whichever is newest.
s3 = s.client("s3")
keys = [o for pre in ("prices/daily/", "prices/manual/", "prices/backfill/")
        for o in s3.list_objects_v2(Bucket=bucket, Prefix=pre).get("Contents", [])]
if not keys:
    sys.exit("no price files in S3 yet; load the backfill first")
latest = max(keys, key=lambda o: o["Key"].split("/")[-1])
rows = list(csv.DictReader(io.StringIO(s3.get_object(Bucket=bucket, Key=latest["Key"])["Body"].read().decode())))
last_date = max(r["date"] for r in rows)
out = io.StringIO()
w = csv.writer(out)
w.writerow(["date", "ticker", "open", "high", "low", "close", "volume"])
for r in rows:
    if r["date"] != last_date:
        continue
    close = float(r["close"])
    f = 1.0 if r["ticker"] in ("TBILL", "GOLD", "USDPKR") else 1 - a.drop / 100
    c = round(close * f, 4)
    w.writerow([day, r["ticker"], c, c, c, c, r.get("volume") or 0])
name = f"simulated-{day}.csv"
open(name, "w").write(out.getvalue())
print(f"wrote {name} (drop {a.drop}% vs {last_date})")
if a.upload:
    key = f"prices/manual/{day}.csv"
    s3.put_object(Bucket=bucket, Key=key, Body=out.getvalue().encode(), ContentType="text/csv")
    print(f"uploaded s3://{bucket}/{key}")
else:
    print("dry run; re-run with --upload to trigger ingest + nightly + alerts", file=sys.stderr)
