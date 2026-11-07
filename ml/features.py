"""Forecast feature builder (SPEC section 9), shared by training and inference.

Single file, numpy/pandas/stdlib only, so backend and Lambdas can import it.

Public API:
    FEATURES, HORIZONS, SERIES, inference_rows(prices, as_of, volume=None), to_csv_lines(df)
Training API: training_frame(prices, volume, suspect) -> long frame with `target`.

`prices` / `volume` / `suspect` are wide frames: DatetimeIndex, one column per series.
Everything at date t uses data <= t only (rolling windows, no centering).
"""
import numpy as np
import pandas as pd

HORIZONS = (5, 21)
SERIES = ["HBL", "MCB", "MEBL", "OGDC", "PPL", "PSO", "FFC", "EFERT", "LUCK", "DGKC", "HUBC", "SYS", "INDU",
          "SEARL", "ENGROH", "KSE100", "GOLD", "USDPKR"]
FEATURES_SPEC = ["ret_1", "ret_5", "ret_21", "ret_63", "vol_21", "vol_63", "vol_ratio", "ma50_gap", "ma200_gap",
                 "drawdown_252", "volume_ratio_20", "kse_ret_21", "kse_vol_21", "usdpkr_ret_21",
                 "asset_class_id", "sector_id", "horizon"]
# Short-memory set (look-back <= 63 days) plus pooled cross-sectional features.
FEATURES_SHORT = ["ret_1", "ret_5", "ret_21", "ret_63", "vol_21", "vol_63", "vol_ratio", "ma50_gap", "drawdown_63",
                  "volume_ratio_20", "kse_ret_21", "kse_vol_21", "usdpkr_ret_21", "rel_kse_21", "xs_rank_ret_21",
                  "asset_class_id", "sector_id", "horizon"]
ALL_FEATURES = list(dict.fromkeys(FEATURES_SPEC + FEATURES_SHORT))
FEATURES = FEATURES_SPEC  # the set the deployed model uses (order = request column order)

ASSET_CLASS_IDS = {"equity": 0, "index": 1, "commodity": 2, "fx": 3}
SECTOR_IDS = {"Banks": 0, "Oil & Gas Exploration": 1, "Oil & Gas Marketing": 2, "Fertilizer": 3, "Cement": 4,
              "Power": 5, "Technology": 6, "Automobile": 7, "Pharmaceuticals": 8, "Holding / Conglomerate": 9,
              "Index": 10, "Gold": 11, "Currency": 12}
_SECTOR = {"HBL": "Banks", "MCB": "Banks", "MEBL": "Banks", "OGDC": "Oil & Gas Exploration",
           "PPL": "Oil & Gas Exploration", "PSO": "Oil & Gas Marketing", "FFC": "Fertilizer", "EFERT": "Fertilizer",
           "LUCK": "Cement", "DGKC": "Cement", "HUBC": "Power", "SYS": "Technology", "INDU": "Automobile",
           "SEARL": "Pharmaceuticals", "ENGROH": "Holding / Conglomerate", "KSE100": "Index", "GOLD": "Gold",
           "USDPKR": "Currency"}
_CLASS = {"KSE100": "index", "GOLD": "commodity", "USDPKR": "fx"}
ASSET_CLASS_ID = {s: ASSET_CLASS_IDS[_CLASS.get(s, "equity")] for s in SERIES}
SECTOR_ID = {s: SECTOR_IDS[_SECTOR[s]] for s in SERIES}
ANN = 252


def _panel(prices: pd.DataFrame, volume: pd.DataFrame | None) -> dict[str, pd.DataFrame]:
    """Per-feature wide frames (every value at t depends on rows <= t)."""
    p = prices.reindex(columns=SERIES).astype(float)
    lp = np.log(p)
    r1 = lp.diff()
    f = {"ret_1": r1, "ret_5": lp.diff(5), "ret_21": lp.diff(21), "ret_63": lp.diff(63)}
    f["vol_21"] = r1.rolling(21).std() * np.sqrt(ANN)
    f["vol_63"] = r1.rolling(63).std() * np.sqrt(ANN)
    f["vol_ratio"] = f["vol_21"] / f["vol_63"]
    f["ma50_gap"] = p / p.rolling(50).mean() - 1
    f["ma200_gap"] = p / p.rolling(200).mean() - 1
    f["drawdown_252"] = p / p.rolling(252, min_periods=252).max() - 1
    f["drawdown_63"] = p / p.rolling(63, min_periods=63).max() - 1
    f["rel_kse_21"] = f["ret_21"].sub(f["ret_21"]["KSE100"], axis=0)
    f["xs_rank_ret_21"] = f["ret_21"].rank(axis=1, pct=True)
    if volume is None:
        vr = pd.DataFrame(0.0, index=p.index, columns=SERIES)
    else:
        v = volume.reindex(index=p.index, columns=SERIES).astype(float)
        vr = (v / v.rolling(20).mean()).replace([np.inf, -np.inf], np.nan).fillna(0.0)
    for s in SERIES:  # non-equities have no meaningful volume
        if ASSET_CLASS_ID[s] != 0:
            vr[s] = 0.0
    f["volume_ratio_20"] = vr
    ctx = {"kse_ret_21": f["ret_21"]["KSE100"], "kse_vol_21": f["vol_21"]["KSE100"],
           "usdpkr_ret_21": f["ret_21"]["USDPKR"]}
    for k, ser in ctx.items():
        f[k] = pd.DataFrame({s: ser for s in SERIES})
    return f


def _long(f: dict[str, pd.DataFrame], dates: pd.Index, prices: pd.DataFrame) -> pd.DataFrame:
    """Long frame indexed (date, series, horizon) with FEATURES plus close."""
    parts = []
    for h in HORIZONS:
        d = {k: f[k].loc[dates].stack(future_stack=True) for k in f}
        df = pd.DataFrame(d)
        df.index.names = ["date", "series"]
        df["asset_class_id"] = df.index.get_level_values("series").map(ASSET_CLASS_ID).astype(float)
        df["sector_id"] = df.index.get_level_values("series").map(SECTOR_ID).astype(float)
        df["horizon"] = float(h)
        df["close"] = prices.reindex(columns=SERIES).loc[dates].stack(future_stack=True)
        parts.append(df.set_index("horizon", append=True, drop=False))
    return pd.concat(parts, sort=False)


def inference_rows(prices: pd.DataFrame, as_of, volume: pd.DataFrame | None = None) -> pd.DataFrame:
    """36 rows (18 series x horizons 5, 21) as of the last price date <= as_of.
    Index (series, horizon); columns FEATURES + close + vol_21 (vol_21 is also a feature)."""
    prices = prices.sort_index().loc[:pd.Timestamp(as_of)]
    if volume is not None:
        volume = volume.sort_index().loc[:pd.Timestamp(as_of)]
    t = prices.index[-1]
    df = _long(_panel(prices, volume), pd.Index([t]), prices).droplevel("date")
    df = df.reorder_levels(["series", "horizon"]).sort_index()
    df = df.loc[[(s, h) for s in SERIES for h in HORIZONS]]
    df.index = pd.MultiIndex.from_tuples([(s, int(h)) for s, h in df.index], names=["series", "horizon"])  # horizon is a float feature
    return df[FEATURES + ["close"]].assign(vol_21=df["vol_21"])


def to_csv_lines(df: pd.DataFrame) -> str:
    """Headerless CSV body in FEATURES order, one line per row (the SageMaker request payload)."""
    return "\n".join(",".join(repr(float(x)) for x in row) for row in df[FEATURES].to_numpy())


def training_frame(prices: pd.DataFrame, volume: pd.DataFrame | None = None,
                   suspect: pd.DataFrame | None = None) -> pd.DataFrame:
    """Long frame (columns date, series, ALL_FEATURES, close, target) for every (series, t, h) with a full
    feature set and a known target. Rows are dropped when a suspect day of that series lies in
    [t-63, t+h] (contaminated features or target)."""
    prices = prices.sort_index()
    f = _panel(prices, volume)
    lp = np.log(prices.reindex(columns=SERIES).astype(float))
    sus = (suspect.reindex(index=prices.index, columns=SERIES).fillna(False).astype(float)
           if suspect is not None else pd.DataFrame(0.0, index=prices.index, columns=SERIES))
    past = sus.rolling(64, min_periods=1).max()
    base = _long(f, prices.index, prices).reset_index(level="horizon", drop=True)
    out = []
    for h in HORIZONS:
        df = base[base["horizon"] == h].copy()
        tgt = (lp.shift(-h) - lp).stack(future_stack=True)
        fwd = sus.iloc[::-1].rolling(h, min_periods=1).max().iloc[::-1].shift(-1).stack(future_stack=True)
        df["target"] = tgt.reindex(df.index)
        bad = (past.stack(future_stack=True).reindex(df.index).fillna(0) > 0) | (fwd.reindex(df.index).fillna(1) > 0)
        out.append(df[~bad.to_numpy()].dropna(subset=ALL_FEATURES + ["target", "close"]))
    return pd.concat(out, sort=False).reset_index().sort_values(["date", "series", "horizon"], ignore_index=True)
