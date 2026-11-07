"""Drill: SPEC bolt 7 "poison message reaches the DLQ and fires its alarm".
Sends a message for a job id that does not exist (analysis-worker raises "unknown job"), waits until SQS moves it to
risklens-analysis-jobs-dlq after maxReceiveCount (3), then waits for alarm risklens-dlq-not-empty = ALARM (email goes to the ops topic).
The jobs queue has a 1800 s visibility timeout, so the native path takes about 90 min; --fast makes this script do the failed receives itself
(VisibilityTimeout 0), which takes seconds and uses the same SQS redrive policy. --purge deletes ONLY the poison message (matched by its
unique marker) from the DLQ afterwards; it never purges the queue. A poison message cannot be usefully redriven, so there is no redrive option.
Run: .venv/bin/python scripts/drills/dlq_drill.py [--dry-run] [--fast] [--purge]"""
import argparse
import datetime as dt
import json
import sys
import time
import uuid

import boto3

ap = argparse.ArgumentParser()
ap.add_argument("--dry-run", action="store_true")
ap.add_argument("--fast", action="store_true")
ap.add_argument("--purge", action="store_true")
ap.add_argument("--timeout-min", type=int, default=120)
a = ap.parse_args()

s = boto3.Session(profile_name="risklens", region_name="us-east-1")
sqs, cw = s.client("sqs"), s.client("cloudwatch")
JOBS, DLQ, ALARM = "risklens-analysis-jobs", "risklens-analysis-jobs-dlq", "risklens-dlq-not-empty"
jobs_url, dlq_url = (sqs.get_queue_url(QueueName=n)["QueueUrl"] for n in (JOBS, DLQ))
attrs = sqs.get_queue_attributes(QueueUrl=jobs_url, AttributeNames=["RedrivePolicy", "VisibilityTimeout"])["Attributes"]
max_rc = int(json.loads(attrs["RedrivePolicy"])["maxReceiveCount"])
dlq_depth = lambda: int(sqs.get_queue_attributes(QueueUrl=dlq_url, AttributeNames=["ApproximateNumberOfMessages"])["Attributes"]["ApproximateNumberOfMessages"])  # noqa: E731
marker = f"dlq-drill-{uuid.uuid4()}"
body = json.dumps({"job_id": "00000000-0000-0000-0000-00000000dead", "type": "poison", "drill": marker})

if a.dry_run:
    state = cw.describe_alarms(AlarmNames=[ALARM])["MetricAlarms"]
    print(f"[dry-run] queues found: {JOBS} (maxReceiveCount {max_rc}, visibility {attrs['VisibilityTimeout']} s), {DLQ} (depth now {dlq_depth()})")
    print(f"[dry-run] alarm {ALARM} currently {state[0]['StateValue'] if state else 'NOT FOUND'}")
    print(f"[dry-run] would send: {body}")
    print("[dry-run] would " + ("receive it " + str(max_rc + 1) + "x with VisibilityTimeout 0 to push it over maxReceiveCount (--fast)" if a.fast
          else f"wait up to {a.timeout_min} min for the worker Lambda to fail it {max_rc}x (about {max_rc * int(attrs['VisibilityTimeout']) // 60} min)")
          + f", then poll {DLQ} and alarm {ALARM}" + (", then delete only the marker message from the DLQ" if a.purge else " (message left in the DLQ; add --purge)"))
    sys.exit(0)

if dlq_depth():
    sys.exit(f"FAIL precondition: DLQ already holds {dlq_depth()} message(s); inspect them before the drill (this script will not touch them)")
if a.fast:  # --fast receives with visibility 0, which would bump the receive count of any real message
    q = sqs.get_queue_attributes(QueueUrl=jobs_url, AttributeNames=["ApproximateNumberOfMessages", "ApproximateNumberOfMessagesNotVisible"])["Attributes"]
    if int(q["ApproximateNumberOfMessages"]) + int(q["ApproximateNumberOfMessagesNotVisible"]):
        sys.exit("FAIL precondition: jobs queue not empty; wait for it to drain or run without --fast")
t0 = dt.datetime.now(dt.timezone.utc)
sqs.send_message(QueueUrl=jobs_url, MessageBody=body)
print(f"sent poison message {marker} at {t0:%H:%M:%S}Z")

if a.fast:  # compete with the worker for the message; every receive (by either side) increments the receive count
    for i in range(max_rc + 3):
        for _ in sqs.receive_message(QueueUrl=jobs_url, MaxNumberOfMessages=1, VisibilityTimeout=0, WaitTimeSeconds=2).get("Messages", []):
            pass  # receiving is the point: each receive increments ApproximateReceiveCount
        if dlq_depth():
            break

t_dlq = None
deadline = time.time() + a.timeout_min * 60
while time.time() < deadline:
    if dlq_depth():
        t_dlq = dt.datetime.now(dt.timezone.utc)
        break
    time.sleep(20)
if not t_dlq:
    sys.exit(f"FAIL message not in DLQ after {a.timeout_min} min (check the analysis-worker event source mapping and queue redrive policy)")
print(f"message in DLQ after {(t_dlq - t0).total_seconds():.0f} s")

t_alarm = None
while time.time() < deadline:
    al = cw.describe_alarms(AlarmNames=[ALARM])["MetricAlarms"][0]
    if al["StateValue"] == "ALARM":
        t_alarm = dt.datetime.now(dt.timezone.utc)
        break
    time.sleep(20)
msgs = sqs.receive_message(QueueUrl=dlq_url, MaxNumberOfMessages=10, VisibilityTimeout=30, WaitTimeSeconds=2).get("Messages", [])
ours = [m for m in msgs if marker in m["Body"]]
print("\n=== EVIDENCE ===")
print(f"poison body found in DLQ: {bool(ours)}; receive count seen on DLQ side: {ours[0]['Attributes'].get('ApproximateReceiveCount') if ours else 'n/a'}")
print(f"alarm {ALARM}: " + (f"ALARM after {(t_alarm - t0).total_seconds():.0f} s from send (email to ops topic: confirm in inbox + screenshot)" if t_alarm else "did NOT reach ALARM"))
ok = bool(ours) and t_alarm is not None
print("PASS poison reaches DLQ and fires the alarm" if ok else "FAIL")

if a.purge:
    for m in ours:
        sqs.delete_message(QueueUrl=dlq_url, ReceiptHandle=m["ReceiptHandle"])
    print(f"purged {len(ours)} drill message(s) from the DLQ; alarm returns to OK within a few minutes (screenshot that too)")
else:
    print("poison message left in the DLQ (alarm stays red). Clean up: a re-run is blocked until the DLQ is empty, so delete it in the console (SQS > risklens-analysis-jobs-dlq > Poll).")
sys.exit(0 if ok else 1)
