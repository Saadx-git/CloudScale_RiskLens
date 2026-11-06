"""Merge a KSE-100 history file (investing.com style: Date mm/dd/yyyy, Price, Open, High, Low, Vol. like 195.81M) into the
normalized yearly files. Usage: python3 scripts/backfill/add_kse100.py "data/Karachi 100 Historical Data.csv" data/real
Rows after the last stock date (HBL) are written to <folder>/kse100_after_stock_data.csv instead, so the index never runs ahead of
the stocks and leaves a flat-stock hole; load them once the stock gap is filled."""
import csv
import sys
from datetime import datetime
from pathlib import Path

src, folder = Path(sys.argv[1]), Path(sys.argv[2])
files = sorted(folder.glob("[0-9][0-9][0-9][0-9].csv"))
data = {f: list(csv.DictReader(f.open())) for f in files}
last_stock = max(r["date"] for rs in data.values() for r in rs if r["ticker"] == "HBL")


def num(v: str) -> float:
    return float(v.replace(",", "").strip())


def vol(v: str) -> int:
    v = v.strip().replace(",", "")
    mult = {"K": 1e3, "M": 1e6, "B": 1e9}.get(v[-1:].upper(), 1)
    return int(float(v.rstrip("KMBkmb") or 0) * mult)


rows = []
for r in csv.DictReader(src.open(encoding="utf-8-sig")):
    d = datetime.strptime(r["Date"], "%m/%d/%Y").date().isoformat()
    c = num(r["Price"])
    rows.append({"date": d, "ticker": "KSE100", "open": num(r["Open"]), "high": num(r["High"]), "low": num(r["Low"]),
                 "close": c, "volume": vol(r["Vol."])})
inside = [r for r in rows if r["date"] <= last_stock]
after = [r for r in rows if r["date"] > last_stock]
by_year: dict[str, list] = {}
for r in inside:
    by_year.setdefault(r["date"][:4], []).append(r)
for f, rs in data.items():
    keep = [r for r in rs if r["ticker"] != "KSE100"] + by_year.get(f.stem, [])
    with f.open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=["date", "ticker", "open", "high", "low", "close", "volume"])
        w.writeheader()
        w.writerows(sorted(keep, key=lambda r: (r["date"], r["ticker"])))
with (folder / "kse100_after_stock_data.csv").open("w", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=["date", "ticker", "open", "high", "low", "close", "volume"])
    w.writeheader()
    w.writerows(sorted(after, key=lambda r: r["date"]))
print(f"KSE100: {len(inside)} rows merged up to {last_stock}; {len(after)} later rows held back in kse100_after_stock_data.csv")
