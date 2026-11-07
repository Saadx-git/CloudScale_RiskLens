"""Evaluate the trained model on the validation set (SPEC section 9, C3).

Usage: .venv/bin/python ml/evaluate.py [model.tar.gz]   (default ml/artifacts/model/model.tar.gz)
Reads build/ml/{train,validation}/ and validation_index.csv from ml/build_dataset.py.
Writes ml/artifacts/eval.json and z10/z90 per horizon into ml/artifacts/forecast_meta.json.
Baselines: zero return, and historical mean drift (mean training label per horizon).
"""
import json
import pickle
import sys
import tarfile
from pathlib import Path

import numpy as np
import pandas as pd
import xgboost as xgb

ROOT = Path(__file__).resolve().parent.parent
BUILD = ROOT / "build" / "ml"
ART = ROOT / "ml" / "artifacts"


def metrics(y, p, z=None):
    m = {"mae": float(np.mean(np.abs(y - p))), "rmse": float(np.sqrt(np.mean((y - p) ** 2))),
         "direction_accuracy": float(np.mean(np.sign(p) == np.sign(y)))}
    return m


def main():
    tar = Path(sys.argv[1]) if len(sys.argv) > 1 else ART / "model" / "model.tar.gz"
    with tarfile.open(tar) as t:
        bst = pickle.load(t.extractfile("xgboost-model"))
    va = np.loadtxt(BUILD / "validation" / "validation.csv", delimiter=",")
    tr = np.loadtxt(BUILD / "train" / "train.csv", delimiter=",")
    idx = pd.read_csv(BUILD / "validation_index.csv")
    meta = json.loads((ART / "forecast_meta.json").read_text())
    h_col = meta["features"].index("horizon") + 1
    y, pred = va[:, 0], bst.predict(xgb.DMatrix(va[:, 1:]))
    scale = idx["vol_21"].to_numpy() * np.sqrt(idx["horizon"].to_numpy() / 252)
    z = (y - pred) / scale
    out, z10, z90 = {}, {}, {}
    for h in meta["horizons"]:
        m = va[:, h_col] == h
        drift = tr[tr[:, h_col] == h, 0].mean()
        z10[str(h)], z90[str(h)] = float(np.percentile(z[m], 10)), float(np.percentile(z[m], 90))
        lo, hi = pred[m] + z10[str(h)] * scale[m], pred[m] + z90[str(h)] * scale[m]
        out[str(h)] = {
            "n": int(m.sum()), "model": metrics(y[m], pred[m]),
            "baseline_zero": {**metrics(y[m], np.zeros(m.sum())), "direction_accuracy": None},  # sign(0) is undefined
            "baseline_mean_drift": metrics(y[m], np.full(m.sum(), drift)),
            "band_coverage_10_90": float(np.mean((y[m] >= lo) & (y[m] <= hi))),
            "mean_drift": float(drift),
        }
    ART.mkdir(exist_ok=True)
    (ART / "eval.json").write_text(json.dumps(out, indent=2) + "\n")
    meta.update({"z10": z10, "z90": z90, "z_basis": "in-sample on validation (band coverage is optimistic by construction)"})
    (ART / "forecast_meta.json").write_text(json.dumps(meta, indent=2) + "\n")
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
