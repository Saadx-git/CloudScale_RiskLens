"""Merge the fetched gap files into the normalized dataset, then add the held-back KSE-100 rows and gold/FX for the new dates.
Usage: .venv/bin/python scripts/backfill/merge_gap.py data/real_gap data/real
Afterwards run: .venv/bin/python scripts/backfill/add_fx_gold.py data/real"""
import csv
import sys
from pathlib import Path

gap, real = Path(sys.argv[1]), Path(sys.argv[2])
FIELDS = ["date", "ticker", "open", "high", "low", "close", "volume"]
new_by_year: dict[str, list] = {}
for f in sorted(gap.glob("[0-9][0-9][0-9][0-9].csv")):
    new_by_year.setdefault(f.stem, []).extend(csv.DictReader(f.open()))
kse_tail = real / "kse100_after_stock_data.csv"
if kse_tail.exists():
    for r in csv.DictReader(kse_tail.open()):
        new_by_year.setdefault(r["date"][:4], []).append(r)
for year, add in new_by_year.items():
    f = real / f"{year}.csv"
    old = list(csv.DictReader(f.open())) if f.exists() else []
    keys = {(r["date"], r["ticker"]) for r in add}
    merged = [r for r in old if (r["date"], r["ticker"]) not in keys] + add
    with f.open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(sorted(merged, key=lambda r: (r["date"], r["ticker"])))
    print(f"{year}.csv: {len(merged)} rows ({len(add)} added/updated)")
