import numpy as np
import pandas as pd
import pytest
from app.services import forecast as svc
from app.services import sagemaker
from test_api import make_portfolio

SERIES = ["HBL", "OGDC", "LUCK", "SYS", "GOLD"]
META = {"z10": {"5": -1.2, "21": -1.3}, "z90": {"5": 1.2, "21": 1.3},
        "validation_start": "2026-01-01", "validation_end": "2026-10-01"}


class StubFeatures:
    """Same contract as ml/features.py, without the real feature maths."""
    SERIES = SERIES

    @staticmethod
    def inference_rows(prices, as_of, volume=None):
        idx = pd.MultiIndex.from_product([SERIES, (5, 21)], names=["series", "horizon"])
        close = [float(prices.loc[:as_of, s].iloc[-1]) for s, _ in idx]
        return pd.DataFrame({"f0": 0.0, "close": close, "vol_21": 0.2}, index=idx)

    @staticmethod
    def to_csv_lines(df):
        return "\n".join(",".join(map(str, r)) for r in df[["f0"]].to_numpy())


@pytest.fixture(autouse=True)
def stub(monkeypatch):
    monkeypatch.setattr(svc, "get_features", lambda: StubFeatures)
    monkeypatch.setattr(svc, "load_meta", lambda: META)


def test_parse_predictions_both_separators():
    assert sagemaker.parse_predictions("0.1\n0.2\n") == [0.1, 0.2]
    assert sagemaker.parse_predictions("0.1,0.2,0.3") == [0.1, 0.2, 0.3]


async def test_portfolio_forecast_shape(client, h1):
    pid = await make_portfolio(client, h1)
    r = await client.get(f"/api/v1/portfolios/{pid}/forecast?horizon=5", headers=h1)
    assert r.status_code == 200, r.text
    j = r.json()
    assert j["horizon"] == 5 and set(j["horizons"]) == {"5", "21"}
    hbl = next(x for x in j["holdings"] if x["ticker"] == "HBL")
    assert hbl["p10"] < hbl["p50"] < hbl["p90"]
    assert hbl["p50"] == pytest.approx(hbl["last"] * np.exp(0.01))
    assert "TBILL" not in [x["ticker"] for x in j["holdings"]]
    fan = j["fan"]
    assert fan["p10"] < fan["p50"] < fan["p90"] and fan["today"] > 0
    assert "Approximation" in j["fan_note"]
    assert (await client.get(f"/api/v1/portfolios/{pid}/forecast?horizon=7", headers=h1)).status_code == 422


async def test_backtest_in_and_out_of_period(client, h1):
    ok = await client.get("/api/v1/forecasts/backtest?date=2026-06-01&series=HBL", headers=h1)
    assert ok.status_code == 200, ok.text
    f = ok.json()["forecasts"]
    assert set(f) == {"5", "21"} and f["5"]["realized"] is not None and f["5"]["p10"] < f["5"]["p90"]
    old = await client.get("/api/v1/forecasts/backtest?date=2024-01-02&ticker=HBL", headers=h1)
    assert old.status_code == 422 and old.json()["error"]["code"] == "out_of_validation_period"
    assert (await client.get("/api/v1/forecasts/backtest?date=2026-06-01&series=NOPE", headers=h1)).status_code == 422


async def test_evaluation_from_file_and_503(client, h1, monkeypatch, tmp_path):
    (tmp_path / "eval.json").write_text('{"horizons": {"5": {"mae": 0.03}}}')
    monkeypatch.setattr(svc, "_meta_path", lambda: tmp_path / "forecast_meta.json")
    r = await client.get("/api/v1/forecasts/evaluation", headers=h1)
    assert r.status_code == 200 and r.json()["metrics"]["horizons"]["5"]["mae"] == 0.03
    assert r.json()["validation"]["start"] == "2026-01-01"

    class Down:
        def invoke(self, body):
            raise sagemaker.SageMakerError("endpoint down")

    monkeypatch.setattr(svc, "get_sagemaker", lambda: Down())
    pid = await make_portfolio(client, h1)
    for url in (f"/api/v1/portfolios/{pid}/forecast", "/api/v1/forecasts/backtest?date=2026-06-01&series=HBL"):
        r = await client.get(url, headers=h1)
        assert r.status_code == 503 and r.json()["error"]["code"] == "forecast_unavailable"
