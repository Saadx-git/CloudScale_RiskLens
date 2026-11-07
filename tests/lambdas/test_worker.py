import re

import pytest
from analysis_worker.handler import process_job
from market_api.handler import build_summary
from shared import db

from risk_engine import RiskConfig


def make_job(conn, type_, params=None):
    return str(db.rows(conn, "INSERT INTO jobs (user_id, portfolio_id, type, params) VALUES (:u, :p, :t, CAST(:pa AS jsonb)) RETURNING id",
                       u=conn.uid, p=conn.pid, t=type_, pa=db.jdump(params or {}))[0]["id"])


def test_nightly_writes_regime_snapshot_and_alerts_once(loaded):
    published = []
    pub = lambda s, m, u: published.append((s, u)) or "msg-1"  # noqa: E731
    loaded.run("INSERT INTO alert_limits (portfolio_id, metric, threshold) VALUES (:p, 'var95_1d_pct', 0.0001)", p=loaded.pid)
    job = make_job(loaded, "nightly")
    res = process_job(loaded, {"job_id": job}, pub, RiskConfig())
    assert res["snapshots"] == 1 and res["alerts"] == 1 and len(published) == 1
    assert published[0][1] == str(loaded.uid)
    assert loaded.run("SELECT count(*) FROM regime_history")[0][0] == 1
    assert loaded.run("SELECT count(*) FROM risk_snapshots")[0][0] == 1
    assert db.rows(loaded, "SELECT status FROM jobs WHERE id = :j", j=job)[0]["status"] == "done"
    res2 = process_job(loaded, {"job_id": make_job(loaded, "nightly")}, pub, RiskConfig())
    assert res2["alerts"] == 0 and len(published) == 1  # 24 h de-duplication
    loaded.run("UPDATE alert_limits SET threshold = 0.0002, updated_at = now()")  # the user changed the limit
    res3 = process_job(loaded, {"job_id": make_job(loaded, "nightly")}, pub, RiskConfig())
    assert res3["alerts"] == 1 and len(published) == 2  # a changed limit alerts again


def test_nightly_without_job_row_creates_one(loaded):
    process_job(loaded, {"type": "nightly"}, lambda *a: "m", RiskConfig())
    assert loaded.run("SELECT count(*) FROM jobs WHERE type = 'nightly' AND status = 'done'")[0][0] == 1


def test_montecarlo_job_fills_snapshot(loaded):
    res = process_job(loaded, {"job_id": make_job(loaded, "montecarlo")}, lambda *a: "m", RiskConfig(mc_paths=2000))
    assert len(res["histogram"]["counts"]) == 50
    assert loaded.run("SELECT mc_var95_21d FROM risk_snapshots")[0][0] is not None


def test_stress_all_covers_every_preset(loaded):
    loaded.run("INSERT INTO scenarios (name, shocks, source) VALUES ('p', CAST('{\"kse100_pct\": -5}' AS jsonb), 'preset')")
    res = process_job(loaded, {"job_id": make_job(loaded, "stress_all")}, lambda *a: "m", RiskConfig())
    assert len(res["scenarios"]) == 1
    assert loaded.run("SELECT count(*) FROM stress_results")[0][0] == 1


def test_poison_and_unsupported_jobs_fail_loudly(loaded):
    with pytest.raises(ValueError):
        process_job(loaded, {"job_id": "00000000-0000-0000-0000-000000000000"}, lambda *a: "m", RiskConfig())
    job = make_job(loaded, "csv_import")
    with pytest.raises(NotImplementedError):
        process_job(loaded, {"job_id": job}, lambda *a: "m", RiskConfig())
    assert db.rows(loaded, "SELECT status FROM jobs WHERE id = :j", j=job)[0]["status"] == "failed"


def test_report_job_builds_pdf_and_notifies(loaded):
    stored, notes = {}, []
    loaded.run("INSERT INTO scenarios (name, shocks, source) VALUES ('p', CAST('{\"kse100_pct\": -5}' AS jsonb), 'preset')")
    process_job(loaded, {"job_id": make_job(loaded, "stress_all")}, lambda *a: "m", RiskConfig())
    job = make_job(loaded, "report")
    res = process_job(loaded, {"job_id": job}, lambda s, m, u: notes.append(u) or "m", RiskConfig(),
                      put_object=lambda k, b: stored.update({k: b}), narrate=lambda s: ("Summary\nAll numbers from JSON.", 10, 20))
    key = res["s3_key"]
    assert key == f"reports/{loaded.uid}/{job}.pdf" and stored[key][:5] == b"%PDF-" and len(stored[key]) > 3000
    assert notes == [str(loaded.uid)]
    assert db.rows(loaded, "SELECT s3_key FROM jobs WHERE id = :j", j=job)[0]["s3_key"] == key
    assert loaded.run("SELECT count(*) FROM ai_reports")[0][0] == 1


def test_market_summary(loaded):
    s = build_summary(loaded)
    assert s["as_of"] == "2026-11-05" and s["kse100"]["close"] > 0
    assert len(s["top_movers"]["up"]) == 5 and len(s["top_movers"]["down"]) == 5
    assert s["top_movers"]["up"][0]["change_pct"] >= s["top_movers"]["down"][0]["change_pct"]


class FakeFeats:
    """Stand-in for ml/features.py (same contract)."""
    __file__ = "/nonexistent/features.py"

    @staticmethod
    def inference_rows(prices, as_of, volume=None):
        import pandas as pd

        idx = pd.MultiIndex.from_product([["HBL", "GOLD"], (5, 21)], names=["series", "horizon"])
        return pd.DataFrame({"close": [float(prices.loc[:as_of, s].iloc[-1]) for s, _ in idx], "vol_21": 0.2}, index=idx)

    @staticmethod
    def to_csv_lines(df):
        return "\n".join("0" for _ in range(len(df)))


FMETA = {"z10": {"5": -1.2, "21": -1.3}, "z90": {"5": 1.2, "21": 1.3}}


def test_nightly_forecast_step_upserts(loaded):
    kw = dict(invoke=lambda body: [0.01] * len(body.splitlines()), feats=FakeFeats, fmeta=FMETA)
    from analysis_worker.handler import run_nightly

    res = run_nightly(loaded, {}, lambda *a: "m", RiskConfig(), **kw)
    assert res["forecast"] == {"rows": 4}
    run_nightly(loaded, {}, lambda *a: "m", RiskConfig(), **kw)  # idempotent
    assert loaded.run("SELECT count(*) FROM forecasts")[0][0] == 4
    p10, p50, p90 = loaded.run("""SELECT p10, p50, p90 FROM forecasts f JOIN assets a ON a.id = f.asset_id
                                  WHERE a.ticker = 'HBL' AND horizon_days = 5""")[0]
    assert p10 < p50 < p90


def test_forecast_failure_never_fails_nightly(loaded, monkeypatch):
    def boom(body):
        raise RuntimeError("endpoint down")

    from analysis_worker.handler import run_nightly

    res = run_nightly(loaded, {}, lambda *a: "m", RiskConfig(), invoke=boom, feats=FakeFeats, fmeta=FMETA)
    assert res["snapshots"] == 1 and "endpoint down" in res["forecast"]["error"]
    monkeypatch.delenv("FORECAST_ENDPOINT", raising=False)
    monkeypatch.delenv("SAGEMAKER_ENDPOINT", raising=False)
    assert run_nightly(loaded, {}, lambda *a: "m", RiskConfig())["forecast"] == {"skipped": True}


def _report(conn, narrate):
    stored = {}
    job = make_job(conn, "report")
    process_job(conn, {"job_id": job}, lambda *a: "m", RiskConfig(), put_object=lambda k, b: stored.update({k: b}), narrate=narrate)
    return next(iter(stored.values()))


def test_report_job_full_data_pdf(loaded, tmp_path):
    import os

    from synthetic import synthetic_prices

    ids = {t: i for i, t in loaded.run("SELECT id, ticker FROM assets")}
    loaded.run("UPDATE holdings SET avg_cost = 90 WHERE portfolio_id = :p", p=loaded.pid)
    loaded.run("INSERT INTO scenarios (name, shocks, source) VALUES ('Rupee shock', CAST('{\"usdpkr_pct\": 20}' AS jsonb), 'preset'), "
               "('Market crash', CAST('{\"kse100_pct\": -20}' AS jsonb), 'preset')")
    process_job(loaded, {"job_id": make_job(loaded, "stress_all")}, lambda *a: "m", RiskConfig())
    process_job(loaded, {"job_id": make_job(loaded, "montecarlo")}, lambda *a: "m", RiskConfig(mc_paths=2000))
    loaded.run("INSERT INTO alert_limits (portfolio_id, metric, threshold) VALUES (:p, 'hhi', 0.01), (:p, 'max_drawdown', 0.9)", p=loaded.pid)
    lid = loaded.run("SELECT id FROM alert_limits WHERE metric = 'hhi'")[0][0]
    loaded.run("INSERT INTO alert_events (limit_id, value) VALUES (:l, 0.3)", l=lid)
    last = float(synthetic_prices().HBL.iloc[-1])
    for t in ("HBL", "OGDC"):
        for h, k in ((5, 0.03), (21, 0.07)):
            loaded.run("INSERT INTO forecasts (asset_id, as_of, horizon_days, p10, p50, p90, model_version) VALUES (:a, '2026-11-05', :h, :lo, :m, :hi, 'xgb-v2')",
                       a=ids[t], h=h, lo=last * (1 - k), m=last, hi=last * (1 + k))
    pdf = _report(loaded, lambda s: ("Summary\nFine.\nWhat to watch\nNothing.", 1, 1))
    assert pdf[:5] == b"%PDF-" and len(re.findall(rb"/Type /Page\b(?!s)", pdf)) >= 6
    if os.environ.get("REPORT_SAMPLE"):
        open(os.environ["REPORT_SAMPLE"], "wb").write(pdf)


def test_report_job_without_forecasts_stress_or_narrative(loaded):
    pdf = _report(loaded, lambda s: ("", 0, 0))
    assert pdf[:5] == b"%PDF-" and len(pdf) > 3000
