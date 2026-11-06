"""Convert a downloaded price history into the normalized files prices/backfill/YYYY.csv (one per year).
Usage:
  python3 scripts/backfill/normalize.py INPUT.csv [INPUT2.csv ...] --out data/backfill \
      [--date-col Date --ticker-col Symbol --open-col Open --high-col High --low-col Low --close-col Close --volume-col Volume] \
      [--date-format %d-%b-%Y]
Input may be long format (one row per date and ticker, needs --ticker-col) or one file per ticker
(use --ticker-from-filename, e.g. HBL.csv). TBILL is generated at a constant 100 for every date seen.
Only the 19 universe tickers are kept; rows with a non-positive close are dropped."""
import argparse
import csv
import sys
from collections import defaultdict
from datetime import datetime
from pathlib import Path

UNIVERSE = {"HBL", "MCB", "MEBL", "OGDC", "PPL", "PSO", "FFC", "EFERT", "LUCK", "DGKC", "HUBC", "SYS", "INDU",
            "SEARL", "ENGROH", "KSE100", "GOLD", "USDPKR", "TBILL"}
ALIASES = {"KSE-100": "KSE100", "KSE_100": "KSE100", "KSE100INDEX": "KSE100", "XAU": "GOLD", "USD/PKR": "USDPKR", "USDPKR=X": "USDPKR"}

p = argparse.ArgumentParser()
p.add_argument("inputs", nargs="+")
p.add_argument("--out", default="data/backfill")
p.add_argument("--date-col", default="date")
p.add_argument("--ticker-col", default=None)
p.add_argument("--ticker-from-filename", action="store_true")
for c in ("open", "high", "low", "close", "volume"):
    p.add_argument(f"--{c}-col", default=c)
p.add_argument("--date-format", default=None, help="strptime format; default tries ISO then common PSX formats")
a = p.parse_args()


def parse_date(v: str):
    for fmt in ([a.date_format] if a.date_format else ["%Y-%m-%d", "%d-%b-%Y", "%d/%m/%Y", "%m/%d/%Y", "%b %d, %Y"]):
        try:
            return datetime.strptime(v.strip(), fmt).date()
        except ValueError:
            continue
    raise ValueError(f"unrecognised date {v!r}; pass --date-format")


def num(v):
    v = (v or "").replace(",", "").strip()
    return float(v) if v else None


by_year: dict[int, dict] = defaultdict(dict)
dates = set()
skipped = 0
for path in a.inputs:
    for r in csv.DictReader(open(path, newline="", encoding="utf-8-sig")):
        t = (Path(path).stem if a.ticker_from_filename else r[a.ticker_col]).strip().upper()
        t = ALIASES.get(t, t)
        if t not in UNIVERSE or t == "TBILL":
            skipped += 1
            continue
        d, close = parse_date(r[a.date_col]), num(r[a.close_col])
        if not close or close <= 0:
            skipped += 1
            continue
        o, h, lo = (num(r.get(a.open_col)) or close, num(r.get(a.high_col)) or close, num(r.get(a.low_col)) or close)
        by_year[d.year][(d, t)] = [d.isoformat(), t, o, h, lo, close, int(num(r.get(a.volume_col)) or 0)]
        dates.add(d)
for d in dates:
    by_year[d.year][(d, "TBILL")] = [d.isoformat(), "TBILL", 100.0, 100.0, 100.0, 100.0, 0]
out = Path(a.out)
out.mkdir(parents=True, exist_ok=True)
for year, rows in sorted(by_year.items()):
    with open(out / f"{year}.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["date", "ticker", "open", "high", "low", "close", "volume"])
        w.writerows(rows[k] for k in sorted(rows))
    print(f"{year}.csv: {len(rows)} rows")
tick = {k[1] for y in by_year.values() for k in y}
print(f"tickers found: {len(tick)}/19; missing: {sorted(UNIVERSE - tick) or 'none'}; skipped rows: {skipped}", file=sys.stderr)
