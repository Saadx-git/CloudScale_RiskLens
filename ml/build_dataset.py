"""Build the forecast train/validation CSVs (headerless, label first) from the local normalized price files.

Deviation from SPEC section 9: reads data/real/*.csv + data/daily/*.csv (identical to the live `prices` table,
46,322 rows) instead of an SSM port-forward to RDS. Suspect days use the same rule as the ingest Lambda
(lambdas/prices_ingest/handler.flag_suspect, >11% one-day stock move).

Usage: .venv/bin/python ml/build_dataset.py [--upload]
"""
import argparse
import json
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "lambdas")]
from prices_ingest.handler import flag_suspect  # noqa: E402
from shared.universe import STOCKS  # noqa: E402

from ml.features import (  # noqa: E402
    ASSET_CLASS_IDS,
    FEATURES,
    HORIZONS,
    SECTOR_IDS,
    SERIES,
    training_frame,
)

OUT = ROOT / "build" / "ml"
META = ROOT / "ml" / "artifacts" / "forecast_meta.json"
GAP_DAYS = 21


def load_prices() -> pd.DataFrame:
    files = sorted((ROOT / "data" / "real").glob("[0-9][0-9][0-9][0-9].csv")) + sorted((ROOT / "data" / "daily").glob("*.csv"))
    df = pd.concat([pd.read_csv(f) for f in files], sort=False)
    df = df.drop_duplicates(["date", "ticker"], keep="last")
    df["date"] = pd.to_datetime(df["date"])
    return df.sort_values(["date", "ticker"], ignore_index=True)


def wide(df: pd.DataFrame):
    """Returns (close, volume, suspect) wide frames for the 18 modeled series."""
    rows = df.to_dict("records")
    assets = {t: {"asset_class": "equity" if t in STOCKS else "other"} for t in df["ticker"].unique()}
    flag_suspect(rows, assets, {})
    df = pd.DataFrame(rows)
    d = df[df["ticker"].isin(SERIES)]
    px = d.pivot(index="date", columns="ticker", values="close")[SERIES]
    return px, d.pivot(index="date", columns="ticker", values="volume")[SERIES], \
        d.pivot(index="date", columns="ticker", values="suspect")[SERIES].fillna(False).astype(bool)


def split(frame: pd.DataFrame, dates: pd.DatetimeIndex):
    last = dates[-1]
    val_start = last - pd.DateOffset(months=12)
    train_end = dates[dates.searchsorted(val_start) - GAP_DAYS]  # 21 trading days before validation starts
    tr = frame[frame["date"] <= train_end]
    va = frame[(frame["date"] >= val_start)]
    return tr, va, train_end, val_start, last


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--upload", action="store_true", help="upload to s3://risklens-data-<acct>/ml/forecast/")
    args = ap.parse_args()
    px, vol, sus = wide(load_prices())
    print(f"prices {px.shape}, suspect days {int(sus.to_numpy().sum())}")
    frame = training_frame(px, vol, sus)
    tr, va, train_end, val_start, last = split(frame, px.index)
    OUT.mkdir(parents=True, exist_ok=True)
    for name, d in (("train", tr), ("validation", va)):
        (OUT / name).mkdir(exist_ok=True)
        d[["target"] + FEATURES].to_csv(OUT / name / f"{name}.csv", header=False, index=False)
    va[["date", "series", "horizon", "vol_21", "close", "target"]].to_csv(OUT / "validation_index.csv", index=False)
    print(f"train {len(tr)} rows (<= {train_end.date()}), validation {len(va)} rows ({val_start.date()}..{last.date()})")

    meta = json.loads(META.read_text()) if META.exists() else {}
    meta.update({
        "features": FEATURES, "horizons": list(HORIZONS), "series": SERIES,
        "encodings": {"asset_class_id": ASSET_CLASS_IDS, "sector_id": SECTOR_IDS},
        "label": "forward log return ln(P[t+h]/P[t]); first CSV column, headerless",
        "split": {"train_end": str(train_end.date()), "gap_trading_days": GAP_DAYS,
                  "validation_start": str(val_start.date()), "validation_end": str(last.date())},
        "rows": {"train": len(tr), "validation": len(va)},
        "z10": meta.get("z10"), "z90": meta.get("z90"),  # filled by ml/evaluate.py
    })
    META.parent.mkdir(exist_ok=True)
    META.write_text(json.dumps(meta, indent=2) + "\n")

    if args.upload:
        import boto3
        s = boto3.Session(profile_name="risklens", region_name="us-east-1")
        bucket = f"risklens-data-{s.client('sts').get_caller_identity()['Account']}"
        for name in ("train", "validation"):
            s.client("s3").upload_file(str(OUT / name / f"{name}.csv"), bucket, f"ml/forecast/{name}/{name}.csv")
        print(f"uploaded to s3://{bucket}/ml/forecast/")


if __name__ == "__main__":
    main()
