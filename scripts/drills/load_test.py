"""Drill: SPEC s15/s17 bolt 12 scaling test. Locust headless (60 users, 10 min) against the CloudFront site, then read-only
CloudWatch/ASG evidence. PASS = ASG CPU > 50 %, scale-out to >= 3 instances, no target 5xx burst, error rate < 1 %.
Run:  .venv/bin/python scripts/drills/load_test.py [--dry-run] [--wait-scale-in 25]
Prereq: `make resume` and 2 healthy targets; `pip install locust` into .venv. Afterwards: python3 scripts/schedule_state.py DISABLED / make pause."""
import argparse
import csv
import datetime as dt
import os
import subprocess
import sys
import time

import boto3

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
ASG, ALB_NAME, SITE_DEFAULT = "risklens-asg", "risklens-alb", "https://d32ly73nf0mk2u.cloudfront.net"

ap = argparse.ArgumentParser()
ap.add_argument("--host", default=SITE_DEFAULT)
ap.add_argument("--users", type=int, default=60)
ap.add_argument("--spawn-rate", type=int, default=5)
ap.add_argument("--minutes", type=int, default=10)
ap.add_argument("--wait-scale-in", type=int, default=0, help="extra minutes to wait and check desired capacity returns to 2 (target tracking needs ~15 min)")
ap.add_argument("--dry-run", action="store_true")
a = ap.parse_args()

sess = boto3.Session(profile_name="risklens", region_name="us-east-1")
cw, asg, elb, ssm = (sess.client(x) for x in ("cloudwatch", "autoscaling", "elbv2", "ssm"))
locust = [sys.executable, "-m", "locust", "-f", "scripts/loadtest/locustfile.py", "--host", a.host, "-u", str(a.users),
          "-r", str(a.spawn_rate), "-t", f"{a.minutes}m", "--headless", "--only-summary", "--csv", "build/loadtest"]

if a.dry_run:
    g = asg.describe_auto_scaling_groups(AutoScalingGroupNames=[ASG])["AutoScalingGroups"][0]
    print(f"[dry-run] ASG now min/desired/max = {g['MinSize']}/{g['DesiredCapacity']}/{g['MaxSize']} (needs desired 2 to run the drill)")
    print("[dry-run] would read SSM /risklens/loadtest/key (decrypted, kept in env only), then run:\n  LOADTEST_KEY=*** " + " ".join(locust))
    print(f"[dry-run] would then read CloudWatch for {ASG}/{ALB_NAME}: EC2 CPU, GroupDesiredCapacity, TargetResponseTime p95, Target 5xx, scaling activities")
    print("[dry-run] criteria: max CPU > 50, max desired >= 3, 5xx < 5, locust failures < 1 %"
          + (f", desired back to 2 within {a.wait_scale_in} extra min" if a.wait_scale_in else " (scale-in not checked; use --wait-scale-in)"))
    sys.exit(0)

g = asg.describe_auto_scaling_groups(AutoScalingGroupNames=[ASG])["AutoScalingGroups"][0]
if g["DesiredCapacity"] < 2:
    sys.exit(f"FAIL precondition: ASG desired={g['DesiredCapacity']}; run `make resume` first")
os.makedirs(os.path.join(ROOT, "build"), exist_ok=True)
env = {**os.environ, "LOADTEST_KEY": ssm.get_parameter(Name="/risklens/loadtest/key", WithDecryption=True)["Parameter"]["Value"]}
t0 = dt.datetime.now(dt.timezone.utc)
print(f"start {t0:%H:%M:%S}Z: {a.users} users, {a.minutes} min -> {a.host}", flush=True)
rc = subprocess.run(locust, cwd=ROOT, env=env).returncode
t1 = dt.datetime.now(dt.timezone.utc)

# locust summary row
fails = reqs = 0
p95 = None
with open(os.path.join(ROOT, "build/loadtest_stats.csv")) as f:
    for r in csv.DictReader(f):
        if r["Name"] == "Aggregated":
            reqs, fails, p95 = int(r["Request Count"]), int(r["Failure Count"]), r["95%"]
fail_pct = 100 * fails / max(reqs, 1)

wait_until = t1 + dt.timedelta(minutes=a.wait_scale_in)
desired_series = []
while True:  # optional scale-in wait
    d = asg.describe_auto_scaling_groups(AutoScalingGroupNames=[ASG])["AutoScalingGroups"][0]["DesiredCapacity"]
    desired_series.append((dt.datetime.now(dt.timezone.utc), d))
    if dt.datetime.now(dt.timezone.utc) >= wait_until or (a.wait_scale_in and d <= 2):
        break
    time.sleep(60)
time.sleep(90)  # CloudWatch lag
end = dt.datetime.now(dt.timezone.utc)
lb = elb.describe_load_balancers(Names=[ALB_NAME])["LoadBalancers"][0]["LoadBalancerArn"].split("loadbalancer/")[1]


def stat(ns, metric, dims, **kw):
    r = cw.get_metric_statistics(Namespace=ns, MetricName=metric, Dimensions=dims, StartTime=t0, EndTime=end, Period=60, **kw)
    return sorted(r["Datapoints"], key=lambda x: x["Timestamp"])


cpu = [p["Average"] for p in stat("AWS/EC2", "CPUUtilization", [{"Name": "AutoScalingGroupName", "Value": ASG}], Statistics=["Average"])]
des = [p["Maximum"] for p in stat("AWS/AutoScaling", "GroupDesiredCapacity", [{"Name": "AutoScalingGroupName", "Value": ASG}], Statistics=["Maximum"])]
ins = [p["Maximum"] for p in stat("AWS/AutoScaling", "GroupInServiceInstances", [{"Name": "AutoScalingGroupName", "Value": ASG}], Statistics=["Maximum"])]
lat = [p["ExtendedStatistics"]["p95"] for p in stat("AWS/ApplicationELB", "TargetResponseTime", [{"Name": "LoadBalancer", "Value": lb}], ExtendedStatistics=["p95"])]
e5 = sum(p["Sum"] for p in stat("AWS/ApplicationELB", "HTTPCode_Target_5XX_Count", [{"Name": "LoadBalancer", "Value": lb}], Statistics=["Sum"]))
acts = [x for x in asg.describe_scaling_activities(AutoScalingGroupName=ASG, MaxRecords=20)["Activities"] if x["StartTime"] >= t0]
hist = cw.describe_alarm_history(AlarmName="risklens-asg-cpu-high", HistoryItemType="StateUpdate", StartDate=t0, EndDate=end)["AlarmHistoryItems"]

max_cpu, max_des = max(cpu, default=0), int(max(des + [d for _, d in desired_series], default=0))
print("\n=== EVIDENCE (paste into report; screenshot the dashboard for the same window) ===")
print(f"window {t0:%H:%M}Z-{end:%H:%M}Z | locust: {reqs} requests, {fails} failures ({fail_pct:.2f} %), p95 {p95} ms, exit {rc}")
print(f"ASG avg CPU per minute: max {max_cpu:.1f} %  series {[round(c) for c in cpu]}")
print(f"desired capacity max {max_des}; in-service max {int(max(ins, default=0))}")
print(f"ALB TargetResponseTime p95 max {max(lat, default=0) * 1000:.0f} ms; target 5xx total {int(e5)}")
for x in reversed(acts):
    print(f"  scaling activity {x['StartTime']:%H:%M:%S}Z {x['StatusCode']}: {x['Description']}")
print("  alarm risklens-asg-cpu-high transitions: " + (", ".join(f"{h['Timestamp']:%H:%M} {h['HistorySummary']}" for h in hist) or "none"))
if a.wait_scale_in:
    print(f"  scale-in check: final desired {desired_series[-1][1]} after {a.wait_scale_in} extra min allowed")

checks = [("CPU > 50 %", max_cpu > 50), ("scale-out to >= 3 instances", max_des >= 3), ("target 5xx < 5", e5 < 5), ("locust failures < 1 %", fail_pct < 1)]
if a.wait_scale_in:
    checks.append(("scale-in back to 2", desired_series[-1][1] <= 2))
for n, ok in checks:
    print(("PASS " if ok else "FAIL ") + n)
print("OVERALL " + ("PASS" if all(ok for _, ok in checks) else "FAIL"))
sys.exit(0 if all(ok for _, ok in checks) else 1)
