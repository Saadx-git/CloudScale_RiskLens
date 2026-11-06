"""Enable or disable the daily price-fetch schedule without Terraform: python3 schedule_state.py ENABLED|DISABLED"""
import json
import subprocess
import sys

state = sys.argv[1]
s = json.loads(subprocess.check_output(["aws", "scheduler", "get-schedule", "--name", "risklens-price-fetch"]))
keep = {k: s[k] for k in ("Name", "ScheduleExpression", "FlexibleTimeWindow", "Target", "Description",
                          "ScheduleExpressionTimezone") if k in s}
keep["State"] = state
subprocess.check_call(["aws", "scheduler", "update-schedule", "--cli-input-json", json.dumps(keep)],
                      stdout=subprocess.DEVNULL)
print(f"schedule {state}")
