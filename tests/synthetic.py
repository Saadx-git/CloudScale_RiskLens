import numpy as np
import pandas as pd

STOCKS = ["HBL", "MCB", "MEBL", "OGDC", "PPL", "PSO", "FFC", "EFERT", "LUCK", "DGKC", "HUBC", "SYS", "INDU",
          "SEARL", "ENGROH"]


def synthetic_prices(days: int = 800, seed: int = 0) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    idx = pd.bdate_range(end="2026-11-05", periods=days)
    kse = rng.normal(0.0004, 0.01, days)
    cols = {"KSE100": 45000 * np.exp(np.cumsum(kse))}
    for i, t in enumerate(STOCKS):
        r = (0.6 + 0.05 * i) * kse + rng.normal(0.0003, 0.012, days)
        cols[t] = (50 + 10 * i) * np.exp(np.cumsum(r))
    cols["GOLD"] = 500000 * np.exp(np.cumsum(rng.normal(0.0003, 0.008, days)))
    cols["USDPKR"] = 280 * np.exp(np.cumsum(rng.normal(0.0001, 0.002, days)))
    cols["TBILL"] = np.full(days, 100.0)
    return pd.DataFrame(cols, index=idx)
