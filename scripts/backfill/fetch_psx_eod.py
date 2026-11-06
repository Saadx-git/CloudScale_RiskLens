"""Fetch daily history for the 15 stocks from the PSX portal's own /timeseries/eod/<SYMBOL> endpoint, the same call its
company pages make (date, close, volume, open; no high/low, so high/low are set to max/min(open, close)).
Uses the portal's per-page token (window.__ps._k -> X-Req-Id), one request per symbol with a 2 s pause.
Run it yourself from your own machine:
    .venv/bin/python scripts/backfill/fetch_psx_eod.py --since 2025-10-27 --out data/real_gap
Then merge: .venv/bin/python scripts/backfill/merge_gap.py data/real_gap data/real"""
import argparse
import csv
import datetime as dt
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "lambdas")]
from price_fetcher.handler import PSX, extract_req_id, http_get  # noqa: E402
from shared.universe import STOCKS  # noqa: E402

p = argparse.ArgumentParser()
p.add_argument("--since", default="2025-10-27")
p.add_argument("--out", default="data/real_gap")
a = p.parse_args()
since = dt.date.fromisoformat(a.since)
token = extract_req_id(http_get(PSX + "/").decode("utf-8", "replace"))
rows = []
for i, sym in enumerate(STOCKS):
    raw = http_get(f"{PSX}/timeseries/eod/{sym}", {"X-Requested-With": "XMLHttpRequest", "Referer": PSX + "/", "X-Req-Id": token})
    for ts, close, vol, opn in json.loads(raw)["data"]:
        d = dt.datetime.fromtimestamp(ts, dt.timezone(dt.timedelta(hours=5))).date()
        if d >= since and close:
            o = float(opn) if opn else float(close)
            rows.append({"date": d.isoformat(), "ticker": sym, "open": o, "high": max(o, float(close)), "low": min(o, float(close)),
                         "close": float(close), "volume": int(vol or 0)})
    print(f"{sym}: ok ({i + 1}/{len(STOCKS)})", flush=True)
    time.sleep(2)
out = Path(a.out)
out.mkdir(parents=True, exist_ok=True)
by_year: dict[str, list] = {}
for r in rows:
    by_year.setdefault(r["date"][:4], []).append(r)
for y, rs in by_year.items():
    with (out / f"{y}.csv").open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=["date", "ticker", "open", "high", "low", "close", "volume"])
        w.writeheader()
        w.writerows(sorted(rs, key=lambda r: (r["date"], r["ticker"])))
print(f"{len(rows)} rows since {since} written to {out}")
