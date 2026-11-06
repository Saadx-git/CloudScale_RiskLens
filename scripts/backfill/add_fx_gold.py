"""Add USDPKR and GOLD (PKR per ounce) rows to normalized backfill files using Frankfurter's free history API.
Usage: python3 scripts/backfill/add_fx_gold.py data/real   (reads/writes <year>.csv; uses the trading dates already in the files)
Rates are forward-filled onto PSX trading days. Existing GOLD/USDPKR rows are replaced; stray KSE100 rows are left alone."""
import csv
import json
import sys
import urllib.request
from pathlib import Path

folder = Path(sys.argv[1])
files = sorted(folder.glob("[0-9][0-9][0-9][0-9].csv"))
rows = {f: list(csv.DictReader(f.open())) for f in files}
dates = sorted({r["date"] for rs in rows.values() for r in rs if r["ticker"] == "HBL"})
first, last = dates[0], dates[-1]
url = f"https://api.frankfurter.dev/v2/rates?from={first}&to={last}&base=USD&quotes=PKR,XAU"
req = urllib.request.Request(url, headers={"User-Agent": "risklens-student-project/1.0"})
data = json.loads(urllib.request.urlopen(req, timeout=60).read())
pkr, xau = {}, {}
for x in data:
    (pkr if x["quote"] == "PKR" else xau)[x["date"]] = float(x["rate"])
print(f"fetched {len(pkr)} PKR and {len(xau)} XAU rates for {first}..{last}")
cur_p = cur_x = None
add = {}
for d in dates:
    cur_p, cur_x = pkr.get(d, cur_p), xau.get(d, cur_x)
    if cur_p is None or cur_x is None:
        continue  # before the first published rate
    gold = round(cur_p / cur_x, 2)
    add[d] = [(d, "USDPKR", cur_p), (d, "GOLD", gold)]
for f, rs in rows.items():
    keep = [r for r in rs if r["ticker"] not in ("GOLD", "USDPKR")]
    new = [{"date": d, "ticker": t, "open": v, "high": v, "low": v, "close": v, "volume": 0}
           for r in keep if r["ticker"] == "HBL" for d, t, v in add.get(r["date"], [])]
    out = sorted(keep + new, key=lambda r: (r["date"], r["ticker"]))
    with f.open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=["date", "ticker", "open", "high", "low", "close", "volume"])
        w.writeheader()
        w.writerows(out)
    print(f.name, len(out), "rows")
