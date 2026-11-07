"""Walk-forward evaluation + training-window selection for the forecast model (SPEC section 9).

For each month M of the last ~16 (first 3 only calibrate bands/shrinkage; the rest cover the final 12 months and are scored):
train only on rows whose target window ends on/before the first date of M (train_end = 21 trading days before M),
restricted to the variant's window/weights, predict month M. Early stopping (full-history variants only) uses a small
inner slice at the END of the training window, purged by 21 days from the fit rows; never the scored month.
Bands (z10/z90) and the shrink factor use residuals of PRIOR folds only.

Usage: .venv/bin/python ml/walkforward.py   (writes ml/artifacts/eval.json, z/shrink/training config in forecast_meta.json)
"""
import json
import pickle
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "lambdas")]
from ml.features import FEATURES_SHORT, FEATURES_SPEC  # noqa: E402

GAP = 21          # trading days between training targets and the scored month
INNER = 42        # inner early-stopping slice (trading days at the end of the training window)
N_CAL = 3  # calibration-only months before the scored year
BASE = {"objective": "reg:squarederror", "base_score": 0.0, "max_depth": 4, "eta": 0.05, "subsample": 0.8, "colsample_bytree": 0.8,
        "min_child_weight": 20, "eval_metric": "rmse"}
REG = {**BASE, "max_depth": 2, "min_child_weight": 40}
HPS = {"base": (BASE, 150), "reg": (REG, 60)}  # (params, fixed rounds for short windows)
MAX_ROUNDS, ES_ROUNDS = 400, 40
FSETS = {"spec": FEATURES_SPEC, "short": FEATURES_SHORT}
# name -> (window in trading days or None, half-life or None)
WINDOWS = {"full": (None, None), "w63": (63, None), "w84": (84, None), "w126": (126, None), "w252": (252, None),
           "full_hl63": (None, 63), "full_hl126": (None, 126)}


def fold_rows(frame: pd.DataFrame, dates: pd.DatetimeIndex, m0: int, window, hl, gap=GAP):
    """Rows usable to predict a period starting at trading-day position m0. Returns (fit, inner|None, weights|None).
    Every returned row has date position <= m0 - gap, so its target (<= 21 days ahead) ends on/before dates[m0]."""
    pos = frame["date"].map({d: i for i, d in enumerate(dates)}).to_numpy()
    end = m0 - gap
    keep = pos <= end
    if window:
        keep &= pos > end - window
    sub, p = frame[keep], pos[keep]
    if window is None:  # early stopping: inner slice at the end, purged from fit
        inner = p > end - INNER
        fit = p <= end - INNER - gap
        sub, p, inner_df = sub[fit], p[fit], frame[keep][inner]
    else:
        inner_df = None
    w = 0.5 ** ((end - p) / hl) if hl else None
    return sub, inner_df, w


def fit_predict(fit, inner, w, test, fset, hp, rounds):
    import xgboost as xgb
    params, fixed = HPS[hp]
    d = lambda df, ww=None: xgb.DMatrix(df[fset].to_numpy(), label=df["target"].to_numpy(), weight=ww)  # noqa: E731
    dtr = d(fit, w)
    if inner is None:
        bst = xgb.train(params, dtr, fixed, verbose_eval=False)
        return bst.predict(d(test))
    bst = xgb.train(params, dtr, MAX_ROUNDS, evals=[(d(inner), "inner")], early_stopping_rounds=ES_ROUNDS,
                    verbose_eval=False)
    return bst.predict(d(test), iteration_range=(0, bst.best_iteration + 1))


def make_folds(dates: pd.DatetimeIndex, last_val_start):
    """List of (start_pos, end_pos_exclusive) for calendar months; the first N_CAL precede the month containing last_val_start."""
    per = dates.to_period("M")
    groups = [(np.flatnonzero(per == m)[0], np.flatnonzero(per == m)[-1] + 1) for m in per.unique()]
    first = next(i for i, (a, _) in enumerate(groups) if dates[a] >= last_val_start or dates[groups[i][1] - 1] >= last_val_start)
    return groups[first - N_CAL:]


def run_variant(frame, dates, folds, window, hl, fset_name, hp, val_start):
    out = []
    for k, (a, b) in enumerate(folds):
        m0 = a
        test = frame[(frame["date"] >= dates[a]) & (frame["date"] < dates[b - 1] + pd.Timedelta(days=1))]
        if k >= N_CAL and dates[a] < val_start:  # first scored month starts mid-month
            test = test[test["date"] >= val_start]
        if test.empty:  # trailing days whose targets are not yet known
            continue
        fit, inner, w = fold_rows(frame, dates, m0, window, hl)
        pred = fit_predict(fit, inner, w, test, FSETS[fset_name], hp, None)
        out.append(test[["date", "series", "horizon", "vol_21", "target"]].assign(pred=pred, fold=k))
    return pd.concat(out, ignore_index=True)


def _z(df):
    return (df["target"] - df["pred"]) / (df["vol_21"] * np.sqrt(df["horizon"] / 252))


def _alpha(d):
    """Least-squares shrink through the origin, clipped to [0, 1]."""
    return float(np.clip((d["pred"] * d["target"]).sum() / (d["pred"] ** 2).sum(), 0, 1)) if len(d) else 1.0


def score(preds: pd.DataFrame, mean_drift: dict, shrink: bool):
    """Per-horizon metrics on scored folds. Bands and the shrink factor are fitted on PRIOR folds only (expanding).
    One GLOBAL shrink factor (both horizons pooled) so it can be baked into the single model's leaf values."""
    preds = preds.copy()
    last = int(preds["fold"].max())
    preds["adj"] = preds["pred"]
    if shrink:
        for k in range(N_CAL, last + 1):
            m = preds["fold"] == k
            preds.loc[m, "adj"] = _alpha(preds[preds["fold"] < k]) * preds.loc[m, "pred"]
    preds["z"] = _z(preds.assign(pred=preds["adj"]))
    res = {}
    for h in (5, 21):
        lo, hi, rows = [], [], []
        for k in range(N_CAL, last + 1):
            prior = preds[(preds["fold"] < k) & (preds["horizon"] == h)]
            z10, z90 = np.percentile(prior["z"], [10, 90])
            cur = preds[(preds["fold"] == k) & (preds["horizon"] == h)]
            sc = cur["vol_21"] * np.sqrt(h / 252)
            lo.append(cur["adj"] + z10 * sc)
            hi.append(cur["adj"] + z90 * sc)
            rows.append(cur)
        s = pd.concat(rows)
        y, p = s["target"].to_numpy(), s["adj"].to_numpy()
        cov = float(np.mean((y >= pd.concat(lo).to_numpy()) & (y <= pd.concat(hi).to_numpy())))
        zero_mae = float(np.mean(np.abs(y)))
        res[str(h)] = {
            "n": int(len(s)), "mae": float(np.mean(np.abs(y - p))), "rmse": float(np.sqrt(np.mean((y - p) ** 2))),
            "direction_accuracy": float(np.mean(np.sign(p) == np.sign(y))), "band_coverage": cov,
            "baseline_zero_mae": zero_mae, "baseline_zero_rmse": float(np.sqrt(np.mean(y ** 2))),
            "baseline_mean_mae": float(np.mean(np.abs(y - mean_drift[h][s["fold"].to_numpy()]))),
            "mae_vs_zero": float(np.mean(np.abs(y - p)) / zero_mae)}
    # production values: shrink + bands fitted on ALL folds
    a = _alpha(preds) if shrink else 1.0
    zz = _z(preds.assign(pred=a * preds["pred"]))
    for h in (5, 21):
        zh = zz[preds["horizon"] == h]
        res[str(h)]["final"] = {"shrink": a, "z10": float(np.percentile(zh, 10)), "z90": float(np.percentile(zh, 90))}
    return res


def mean_drifts(frame, dates, folds):
    """Expanding historical mean label per horizon, per scored fold index (train rows only, same purge)."""
    pos = frame["date"].map({d: i for i, d in enumerate(dates)}).to_numpy()
    out = {}
    for h in (5, 21):
        arr = np.zeros(len(folds))
        for k, (a, _) in enumerate(folds):
            m = (pos <= a - GAP) & (frame["horizon"].to_numpy() == h)
            arr[k] = frame.loc[m, "target"].mean()
        out[h] = arr
    return out


def main():
    from ml.build_dataset import ROOT as _r, load_prices, wide  # noqa: F401
    from ml.features import training_frame
    px, vol, sus = wide(load_prices())
    frame = training_frame(px, vol, sus)
    dates = px.index
    val_start = dates[-1] - pd.DateOffset(months=12)
    folds = make_folds(dates, val_start)
    md = mean_drifts(frame, dates, folds)
    cache = ROOT / "build" / "ml" / "wf_preds.pkl"
    cached = pickle.loads(cache.read_bytes()) if cache.exists() else {}
    table = {}
    for fs in FSETS:
        for hp in HPS:
            for name, (win, hl) in WINDOWS.items():
                key = f"{name}|{hp}|{fs}"
                if key not in cached:
                    cached[key] = run_variant(frame, dates, folds, win, hl, fs, hp, val_start)
                    cache.write_bytes(pickle.dumps(cached))
                for shr in (False, True):
                    table[key + ("|shrunk" if shr else "")] = score(cached[key], md, shr)
                print(key, {h: round(table[key][h]["mae_vs_zero"], 4) for h in table[key]}, flush=True)
    (ROOT / "build" / "ml" / "wf_table.json").write_text(json.dumps(table, indent=1))
    finalize(table, dates, val_start)


def finalize(table, dates, val_start):
    """Pick the winner (mean MAE/zero-MAE over horizons, direction accuracy as tie-break) and write artifacts."""
    from ml import features
    art = ROOT / "ml" / "artifacts"
    score_of = lambda r: (round(np.mean([r[h]["mae_vs_zero"] for h in ("5", "21")]), 4),  # noqa: E731
                          -np.mean([r[h]["direction_accuracy"] for h in ("5", "21")]))
    best = min(table, key=lambda k: score_of(table[k]))
    name, hp, fs, *shr = best.split("|")
    win, hl = WINDOWS[name]
    params, fixed = HPS[hp]
    r = table[best]
    cfg = {"variant": best, "feature_set": fs, "window_days": win, "half_life_days": hl, "hp_name": hp,
           "hyperparameters": {k: v for k, v in params.items() if k != "eval_metric"} | {"eval_metric": "rmse"},
           "num_round": fixed if win else MAX_ROUNDS, "early_stopping_rounds": None if win else ES_ROUNDS,
           "shrink": r["5"]["final"]["shrink"], "csv_weights": bool(hl)}
    first = {h: next(iter(table.values()))[h] for h in ("5", "21")}
    comparison = [{"variant": k, "horizons": {h: {m: v[h][m] for m in ("mae", "rmse", "direction_accuracy", "band_coverage",
                                                                       "mae_vs_zero")} for h in ("5", "21")}}
                  for k, v in sorted(table.items(), key=lambda kv: score_of(kv[1]))]
    ev = {"model_version": "xgb-v2",
          "method": "walk-forward monthly over the last 12 months; train ends 21 trading days before each scored month; "
                    "early stopping on an inner slice at the end of the training window; z10/z90 and shrink fitted on "
                    "prior folds only (3 extra calibration months precede the scored year)",
          "chosen": cfg,
          "horizons": {h: {k: r[h][k] for k in ("n", "mae", "rmse", "baseline_zero_mae", "baseline_zero_rmse",
                                                "baseline_mean_mae", "direction_accuracy", "band_coverage", "mae_vs_zero")}
                       for h in ("5", "21")},
          "comparison": comparison}
    (art / "eval.json").write_text(json.dumps(ev, indent=2) + "\n")
    meta = json.loads((art / "forecast_meta.json").read_text())
    ts = meta.get("split", {}).get("train_start")  # written by build_dataset; rerun walkforward after it
    oos_end = dates[dates.searchsorted(pd.Timestamp(ts)) - 22] if ts and cfg["window_days"] else dates[-1]
    meta.update({"model_version": "xgb-v2", "features": features.FEATURES, "training": cfg,
                 "z10": {h: r[h]["final"]["z10"] for h in ("5", "21")},
                 "z90": {h: r[h]["final"]["z90"] for h in ("5", "21")},
                 "z_basis": "standardized out-of-sample residuals of the (shrunk) walk-forward predictions, all folds",
                 "walk_forward": {"start": str(val_start.date()), "end": str(dates[-1].date())},
                 # backtest picker: only dates whose 21-day target ends before the production training window starts
                 "validation": {"start": str(val_start.date()), "end": str(oos_end.date())},
                 "validation_start": str(val_start.date()), "validation_end": str(oos_end.date())})
    (art / "forecast_meta.json").write_text(json.dumps(meta, indent=2) + "\n")
    print("CHOSEN", best, {h: round(r[h]["mae_vs_zero"], 4) for h in ("5", "21")})


if __name__ == "__main__":
    main()
