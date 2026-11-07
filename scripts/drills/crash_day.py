"""Drill: SPEC bolt 12 "simulate_day.py crash day -> alert email". Uploads a synthetic crash day (every stock and the KSE-100 down --drop %,
default 9, below the 11 % suspect guard in lambdas/prices_ingest flag_suspect) for a TEST date, checks ingest -> nightly -> alert, then removes it.
Safety: the test date must be >= 2030-01-01 so it can never collide with real data, and every DELETE is keyed on exactly that date
(plus alert_events sent since that date's ingest run). Real dates are never touched. Run it while the daily fetch is not mid-flight and clean up
right away: while the crash day exists the "latest price date" is 2030-01-02 and a nightly job would use it.
DB access goes through SSM Run Command on an ASG instance (RDS is private). Prereq: stack resumed, real data loaded, and an active alert limit
that a 9 % fall breaches (e.g. 1-day VaR 95 limit of 1 % on a test portfolio; the script reports active limits).
Run: .venv/bin/python scripts/drills/crash_day.py [--dry-run] [--drop 9] [--date 2030-01-02] [--keep] [--cleanup-only]"""
import argparse
import base64
import datetime as dt
import json
import os
import subprocess
import sys
import time

import boto3

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
ap = argparse.ArgumentParser()
ap.add_argument("--date", default="2030-01-02")
ap.add_argument("--drop", type=float, default=9.0)
ap.add_argument("--keep", action="store_true", help="skip cleanup (screenshots first); run --cleanup-only afterwards")
ap.add_argument("--cleanup-only", action="store_true")
ap.add_argument("--dry-run", action="store_true")
a = ap.parse_args()
if dt.date.fromisoformat(a.date) < dt.date(2030, 1, 1):
    sys.exit("refusing: test date must be >= 2030-01-01 so it cannot collide with real price dates")

s = boto3.Session(profile_name="risklens", region_name="us-east-1")
acct = s.client("sts").get_caller_identity()["Account"]
bucket, key = f"risklens-data-{acct}", f"prices/manual/{a.date}.csv"
s3, ssm, asg = s.client("s3"), s.client("ssm"), s.client("autoscaling")

# runs ON the instance; MODE=verify prints counts for the date, MODE=cleanup deletes that date only and prints counts after
REMOTE = r'''
import asyncio, datetime as dt, json, os
from app.db import get_engine
from sqlalchemy import text
D = dt.date.fromisoformat(os.environ["TEST_DATE"]); MODE = os.environ["MODE"]
assert D >= dt.date(2030, 1, 1), "refusing to touch real dates"
async def main():
    async with get_engine().begin() as c:
        q = lambda sql, **p: c.execute(text(sql), p)
        if MODE == "cleanup":
            since = (await q("SELECT min(created_at) FROM ingest_runs WHERE price_date = :d", d=D)).scalar()
            if since:
                await q("DELETE FROM alert_events WHERE sent_at >= :s", s=since)
            await q("DELETE FROM jobs WHERE type = 'nightly' AND params->>'as_of' = :d", d=str(D))
            await q("DELETE FROM risk_snapshots WHERE as_of = :d", d=D)   # cascades ai_reports
            await q("DELETE FROM forecasts WHERE as_of = :d", d=D)
            await q("DELETE FROM regime_history WHERE date = :d", d=D)
            await q("DELETE FROM ingest_runs WHERE price_date = :d", d=D)
            await q("DELETE FROM prices WHERE date = :d", d=D)
        n = lambda sql, **p: q(sql, **p)
        out = {
          "real_last_price_date": str((await n("SELECT max(date) FROM prices WHERE date < '2030-01-01'")).scalar()),
          "prices": (await n("SELECT count(*) FROM prices WHERE date = :d", d=D)).scalar(),
          "prices_suspect": (await n("SELECT count(*) FROM prices WHERE date = :d AND suspect", d=D)).scalar(),
          "ingest_status": [r[0] for r in await n("SELECT status FROM ingest_runs WHERE price_date = :d", d=D)],
          "regime": [r[0] for r in await n("SELECT regime FROM regime_history WHERE date = :d", d=D)],
          "snapshots": (await n("SELECT count(*) FROM risk_snapshots WHERE as_of = :d", d=D)).scalar(),
          "forecast_rows": (await n("SELECT count(*) FROM forecasts WHERE as_of = :d", d=D)).scalar(),
          "nightly_jobs": [r[0] for r in await n("SELECT status FROM jobs WHERE type = 'nightly' AND params->>'as_of' = :d", d=str(D))],
          "active_limits": (await n("SELECT count(*) FROM alert_limits WHERE active")).scalar(),
          "alerts_sent": (await n("SELECT count(*) FROM alert_events WHERE sent_at >= (SELECT min(created_at) FROM ingest_runs WHERE price_date = :d)", d=D)).scalar(),
        }
    print("RESULT " + json.dumps(out))
asyncio.run(main())
'''


def instance():
    g = asg.describe_auto_scaling_groups(AutoScalingGroupNames=["risklens-asg"])["AutoScalingGroups"][0]
    ok = [i["InstanceId"] for i in g["Instances"] if i["LifecycleState"] == "InService"]
    return ok[0] if ok else None


def remote(mode: str) -> dict:
    iid = instance()
    if not iid:
        sys.exit("FAIL no InService ASG instance (make resume first)")
    b64 = base64.b64encode(REMOTE.encode()).decode()
    cmd = (f"cd /opt/risklens && set -a && . /etc/risklens.env && set +a && echo {b64} | base64 -d > /tmp/crashday.py && "
           f"MODE={mode} TEST_DATE={a.date} PYTHONPATH=/opt/risklens:/opt/risklens/vendor python3.12 /tmp/crashday.py; rm -f /tmp/crashday.py")
    cid = ssm.send_command(InstanceIds=[iid], DocumentName="AWS-RunShellScript", Parameters={"commands": [cmd]})["Command"]["CommandId"]
    for _ in range(40):
        time.sleep(3)
        try:
            inv = ssm.get_command_invocation(CommandId=cid, InstanceId=iid)
        except ssm.exceptions.InvocationDoesNotExist:
            continue
        if inv["Status"] not in ("Pending", "InProgress", "Delayed"):
            break
    line = [ln for ln in inv["StandardOutputContent"].splitlines() if ln.startswith("RESULT ")]
    if not line:
        sys.exit(f"FAIL remote {mode}: {inv['Status']} {inv['StandardErrorContent'][-400:]}")
    return json.loads(line[0][7:])


def cleanup():
    print("cleanup: deleting ONLY date", a.date, "rows, the S3 test file and the local CSV")
    r = remote("cleanup")
    s3.delete_object(Bucket=bucket, Key=key)
    for f in (f"simulated-{a.date}.csv",):
        if os.path.exists(os.path.join(ROOT, f)):
            os.remove(os.path.join(ROOT, f))
    gone = r["prices"] == r["snapshots"] == r["forecast_rows"] == 0 and not r["ingest_status"] and not r["regime"] and not r["nightly_jobs"]
    print(f"after cleanup: {r}\n" + ("PASS cleanup complete; real last price date still " + r["real_last_price_date"] if gone else "FAIL leftovers remain; inspect manually"))
    return gone


sim = [sys.executable, "scripts/simulate_day.py", "--date", a.date, "--drop", str(a.drop), "--upload"]
if a.dry_run:
    exists = "Contents" in s3.list_objects_v2(Bucket=bucket, Prefix=key)
    print(f"[dry-run] test date {a.date}, drop {a.drop} % (suspect guard 11 %: {'BELOW, rows stay clean and alerts fire' if a.drop <= 11 else 'ABOVE, rows flagged suspect/excluded, expect NO alert'})")
    print(f"[dry-run] s3://{bucket}/{key} exists already: {exists}; InService instance for SSM: {instance()}")
    print("[dry-run] would run: " + " ".join(sim))
    print("[dry-run] would poll via SSM (remote python on an ASG instance) until ingest ok + nightly done + snapshots + alert_events, <= 10 min")
    print("[dry-run] cleanup would DELETE only rows with date/as_of = " + a.date + " from prices, ingest_runs, regime_history, risk_snapshots(+ai_reports), forecasts, nightly jobs,"
          " alert_events since that ingest; delete the S3 file; remove simulated-" + a.date + ".csv. No other date is selected by any statement.")
    sys.exit(0)

if a.cleanup_only:
    sys.exit(0 if cleanup() else 1)
if "Contents" in s3.list_objects_v2(Bucket=bucket, Prefix=key):
    sys.exit(f"FAIL s3://{bucket}/{key} already exists; run --cleanup-only first")
pre = remote("verify")
if pre["prices"] or pre["ingest_status"]:
    sys.exit(f"FAIL test date already has data in the DB: {pre}; run --cleanup-only first")
print("pre-check:", pre)
if not pre["active_limits"]:
    sys.exit("FAIL no active alert limit exists; set one on a test portfolio first (Alerts page) or no email can fire")
subprocess.run(sim, cwd=ROOT, check=True)
t0 = time.time()
res = {}
while time.time() - t0 < 600:
    time.sleep(20)
    res = remote("verify")
    if res["nightly_jobs"] and all(j in ("done", "failed") for j in res["nightly_jobs"]):
        break
elapsed = time.time() - t0
exp_susp = a.drop > 11
checks = [("ingest_runs ok", res.get("ingest_status") == ["ok"]),
          ("rows loaded", res.get("prices", 0) >= 15),
          ("suspect flags " + ("present (drop > 11)" if exp_susp else "none (drop < 11)"), (res.get("prices_suspect", 0) > 0) == exp_susp),
          ("nightly job done", res.get("nightly_jobs") == ["done"]),
          ("regime + snapshot written", bool(res.get("regime")) and res.get("snapshots", 0) >= 1),
          ("alert_events row written (SNS publish)" if not exp_susp else "no alert expected", (res.get("alerts_sent", 0) >= 1) != exp_susp)]
print("\n=== EVIDENCE ===")
print(f"upload -> nightly done in about {elapsed:.0f} s (20 s poll); {res}")
for n, ok in checks:
    print(("PASS " if ok else "FAIL ") + n)
print("MANUAL: confirm the 'RiskLens alert: ...' email arrived in the inbox and screenshot it (SNS delivery cannot be read from here).")
passed = all(ok for _, ok in checks)
print("OVERALL " + ("PASS" if passed else "FAIL"))
if a.keep:
    print(f"--keep: data for {a.date} left in place; remove with: python3 scripts/drills/crash_day.py --cleanup-only --date {a.date}")
else:
    passed = cleanup() and passed
sys.exit(0 if passed else 1)
