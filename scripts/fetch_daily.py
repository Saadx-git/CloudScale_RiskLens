"""Daily PSX fetch, run from YOUR machine (PSX refuses requests from AWS addresses).

It uses the same method as your curl: load the portal homepage, read its per-page token (window.__ps._k), then request
/market-watch with that token as X-Req-Id. It parses the 15 universe stocks, reads the KSE-100 level and the market date from the
homepage, takes USD/PKR and gold from Frankfurter, writes prices/daily/<market-date>.csv (the normalized format) and uploads it to
the data bucket, which triggers prices-ingest and then the nightly job automatically.

Run once after market close (about 17:00 PKT or later):
    .venv/bin/python scripts/fetch_daily.py              # fetch, save a local copy under data/daily/, upload to S3
    .venv/bin/python scripts/fetch_daily.py --no-upload  # fetch and save locally only
    .venv/bin/python scripts/fetch_daily.py --force      # overwrite a day that is already in S3
Safe to run twice: it skips a day that is already loaded, and it refuses to save a session that may still be open."""
import argparse
import datetime as dt
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "lambdas")]
from price_fetcher.handler import (  # noqa: E402
    PSX,
    build_rows,
    extract_req_id,
    fetch_fx,
    get_with_retry,
    parse_kse100,
    parse_market_watch,
)
from shared.universe import HEADER, STOCKS  # noqa: E402

p = argparse.ArgumentParser()
p.add_argument("--no-upload", action="store_true")
p.add_argument("--force", action="store_true")
a = p.parse_args()

home = get_with_retry(PSX + "/").decode("utf-8", "replace")
market_date, kse, final = parse_kse100(home)
if not market_date:
    sys.exit("could not read the market date from the portal homepage")
today = dt.datetime.now(dt.timezone(dt.timedelta(hours=5))).date().isoformat()
if market_date == today and not final and not a.force:
    sys.exit(f"the {market_date} session may still be open (index last updated before 16:30 PKT); run again after close")

key = f"prices/daily/{market_date}.csv"
bucket = s3 = None
if not a.no_upload:
    import boto3

    sess = boto3.Session(profile_name="risklens", region_name="us-east-1")
    bucket = f"risklens-data-{sess.client('sts').get_caller_identity()['Account']}"
    s3 = sess.client("s3")
    if not a.force and s3.list_objects_v2(Bucket=bucket, Prefix=key, MaxKeys=1).get("KeyCount", 0):
        sys.exit(f"{key} is already loaded (market closed today, or already fetched). Use --force to overwrite.")

html = get_with_retry(f"{PSX}/market-watch", {"X-Requested-With": "XMLHttpRequest", "Referer": PSX + "/",
                                              "X-Req-Id": extract_req_id(home)}).decode("utf-8", "replace")
table = parse_market_watch(html)
missing = [s for s in STOCKS if s not in table]
if missing:
    sys.exit(f"stocks missing from Market Watch: {missing}")
try:
    usdpkr, gold = fetch_fx()
except Exception as e:  # noqa: BLE001
    print("warning: FX/gold unavailable, continuing without them:", e)
    usdpkr = gold = None
rows = build_rows(market_date, table, kse, usdpkr, gold)
body = HEADER + "\n" + "\n".join(rows) + "\n"

out = ROOT / "data" / "daily"
out.mkdir(parents=True, exist_ok=True)
(out / f"{market_date}.csv").write_text(body)
(out / f"{market_date}-market-watch.html").write_text(html)
print(f"market date {market_date}: {len(rows)} rows (KSE-100 {kse}, USD/PKR {usdpkr}, gold PKR/oz {gold and round(gold)})")
print(f"saved data/daily/{market_date}.csv")
if s3:
    db = sess.client("rds").describe_db_instances(DBInstanceIdentifier="risklens-db")["DBInstances"][0]["DBInstanceStatus"]
    if db != "available":
        # stack paused: park the file outside prices/ (no ingest trigger); resume.sh moves it in once RDS is up
        s3.put_object(Bucket=bucket, Key=f"pending/daily/{market_date}.csv", Body=body.encode(), ContentType="text/csv")
        print(f"database is {db}: parked as pending/daily/{market_date}.csv; it loads automatically on the next resume")
        sys.exit(0)
    s3.put_object(Bucket=bucket, Key=key, Body=body.encode(), ContentType="text/csv")
    s3.put_object(Bucket=bucket, Key=f"raw/{market_date}/market-watch.html", Body=html.encode(), ContentType="text/html")
    print(f"uploaded s3://{bucket}/{key}  (ingest and the nightly job start automatically)")
