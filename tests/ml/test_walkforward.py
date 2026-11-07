import numpy as np
import pandas as pd

from ml.features import SERIES, training_frame
from ml.walkforward import GAP, fold_rows, make_folds


def _frame(n=700):
    rng = np.random.default_rng(1)
    idx = pd.bdate_range("2022-01-03", periods=n)
    p = pd.DataFrame(100 * np.exp(rng.normal(0, 0.01, (n, len(SERIES))).cumsum(0)), index=idx, columns=SERIES)
    return training_frame(p), idx


def test_walkforward_never_trains_on_scored_month_targets():
    frame, dates = _frame()
    folds = make_folds(dates, dates[-1] - pd.DateOffset(months=6))
    pos = {d: i for i, d in enumerate(dates)}
    for window, hl in ((None, None), (63, None), (84, None), (None, 63)):
        for a, _ in folds:
            fit, inner, w = fold_rows(frame, dates, a, window, hl)
            for part in (fit, inner):
                if part is None:
                    continue
                end = part["date"].map(pos) + part["horizon"]  # trading day on which the target window closes
                assert (end <= a).all(), (window, hl)
            if window:
                assert (fit["date"].map(pos) > a - GAP - window).all()
            if hl:
                assert len(w) == len(fit) and w.max() <= 1 and w.min() > 0
            if inner is not None:  # inner early-stopping slice is purged from fit rows
                assert pos[inner["date"].min()] - pos[fit["date"].max()] >= GAP


def test_shrink_booster_scales_predictions():
    import xgboost as xgb

    from ml.train import shrink_booster
    rng = np.random.default_rng(0)
    X, y = rng.normal(size=(300, 4)), rng.normal(size=300)
    bst = xgb.train({"max_depth": 3, "base_score": 0.0}, xgb.DMatrix(X, label=y), 20)
    d = xgb.DMatrix(X)
    np.testing.assert_allclose(shrink_booster(bst, 0.25).predict(d), 0.25 * bst.predict(d), rtol=1e-4, atol=1e-6)
