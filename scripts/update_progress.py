#!/usr/bin/env python3
"""Edit docs/progress.json and mirror it into the inline block of docs/progress.html.
  set <bolt> <module> <status> [pct] [note]   (module is created if missing)
  bolt <n> <pct> <status>
  tests <total> <breakdown>
"""
import datetime
import json
import re
import sys
from pathlib import Path

D = Path(__file__).resolve().parent.parent / "docs"
VAL = {"done": 100, "wip": 50, "wait": 60, "ready": 10, "todo": 0}
ST = set(VAL)

def die(m): sys.exit("error: " + m)

def main(a):
    f = D / "progress.json"
    d = json.loads(f.read_text())
    if len(a) >= 4 and a[0] == "set":
        n, mod, st = int(a[1]), a[2], a[3]
        if st not in ST: die("status must be one of " + "/".join(ST))
        b = next((x for x in d["bolts"] if x["n"] == n), None) or die("no bolt %d" % n)
        m = next((x for x in b["modules"] if x["name"] == mod), None)
        if not m:
            m = {"name": mod, "status": st, "note": ""}; b["modules"].append(m)
        m["status"] = st
        pct = int(a[4]) if len(a) > 4 and a[4] != "" else None
        if len(a) > 5: m["note"] = a[5]
        if pct is not None: b["pct"] = pct  # explicit pct wins over recompute
        else: b["pct"] = round(sum(VAL[x["status"]] for x in b["modules"]) / len(b["modules"]))
        if pct is None: b["status"] = "done" if b["pct"] == 100 else b["status"]
    elif len(a) == 4 and a[0] == "bolt":
        if a[3] not in ST: die("bad status")
        b = next((x for x in d["bolts"] if x["n"] == int(a[1])), None) or die("no such bolt")
        b["pct"], b["status"] = int(a[2]), a[3]
    elif len(a) == 3 and a[0] == "tests":
        d["tests"] = {"total": int(a[1]), "breakdown": a[2]}
    else:
        die(__doc__)
    d["updated"] = datetime.datetime.now().astimezone().isoformat(timespec="minutes")
    s = json.dumps(d, indent=2, ensure_ascii=False)
    f.write_text(s + "\n")
    h = D / "progress.html"
    t = h.read_text()
    t, k = re.subn(r'(<script type="application/json" id="data">).*?(</script>)',
                   lambda m: m.group(1) + "\n" + s.replace("</", "<\\/") + "\n" + m.group(2), t, flags=re.S)
    if k != 1: die("inline data block not found in progress.html")
    h.write_text(t)
    print("ok", d["updated"])

main(sys.argv[1:])
