import json
from pathlib import Path

import numpy as np
import pandas as pd

from ml.features import FEATURES, HORIZONS, SERIES, inference_rows, to_csv_lines, training_frame

META = Path(__file__).resolve().parents[2] / "ml" / "artifacts" / "forecast_meta.json"


def prices(n=400, seed=0):
    rng = np.random.default_rng(seed)
    idx = pd.bdate_range("2024-01-01", periods=n)
    return pd.DataFrame(100 * np.exp(rng.normal(0, 0.01, (n, len(SERIES))).cumsum(0)), index=idx, columns=SERIES)


def test_inference_shape_and_csv():
    df = inference_rows(prices(), "2030-01-01")
    assert len(df) == 36 and list(df.columns[:len(FEATURES)]) == FEATURES
    assert {"close", "vol_21"} <= set(df.columns) and not df[FEATURES].isna().any().any()
    assert df.index.get_level_values("horizon").isin(HORIZONS).all()
    lines = to_csv_lines(df).split("\n")
    assert len(lines) == 36 and all(len(line.split(",")) == len(FEATURES) for line in lines)


def test_no_lookahead():
    p = prices()
    t = p.index[300]
    a = inference_rows(p, t)
    p2 = p.copy()
    p2.loc[p2.index > t] *= 5
    pd.testing.assert_frame_equal(a, inference_rows(p2, t))
    # training rows at dates <= t also unchanged by future prices (features only)
    f1, f2 = training_frame(p), training_frame(p2)
    c = FEATURES
    pd.testing.assert_frame_equal(f1[f1["date"] <= t][c].reset_index(drop=True)[:50], f2[f2["date"] <= t][c].reset_index(drop=True)[:50])


def test_suspect_rows_dropped():
    p = prices()
    s = pd.DataFrame(False, index=p.index, columns=SERIES)
    s.iloc[300, 0] = True
    f = training_frame(p, suspect=s)
    d = f[(f["series"] == SERIES[0]) & (f["horizon"] == 21)]["date"]
    assert not ((d >= p.index[300 - 21]) & (d <= p.index[300 + 63])).any()  # t in [s-h, s+63]


def test_meta_matches_features():
    meta = json.loads(META.read_text())
    assert meta["features"] == FEATURES and meta["series"] == SERIES
