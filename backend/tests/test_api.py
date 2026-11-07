import time

from app.services import queue, storage
from helpers import auth


async def make_portfolio(client, h, holdings=None):
    r = await client.post("/api/v1/portfolios", json={"name": "Demo"}, headers=h)
    assert r.status_code == 201
    pid = r.json()["id"]
    holdings = holdings or [{"ticker": t, "quantity": 100} for t in ("HBL", "OGDC", "LUCK", "SYS", "GOLD", "TBILL")]
    r = await client.put(f"/api/v1/portfolios/{pid}/holdings", json=holdings, headers=h)
    assert r.status_code == 200, r.text
    return pid


async def test_health_and_auth(client):
    assert (await client.get("/healthz")).status_code == 200
    r = await client.get("/api/v1/me")
    assert r.status_code == 401 and r.json()["error"]["code"] == "missing_token"
    assert (await client.get("/api/v1/me", headers=auth("a"))).json()["email"] == "a@example.com"


async def test_holdings_validation_and_ownership(client, h1):
    pid = await make_portfolio(client, h1)
    bad = await client.put(f"/api/v1/portfolios/{pid}/holdings", json=[{"ticker": "NOPE", "quantity": 1}], headers=h1)
    assert bad.status_code == 422 and bad.json()["error"]["code"] == "unknown_ticker"
    other = await client.get(f"/api/v1/portfolios/{pid}", headers=auth("user2"))
    assert other.status_code == 404
    assert (await client.get("/api/v1/portfolios/not-a-uuid", headers=h1)).status_code == 404


async def test_risk_all_metrics_fast(client, h1):
    pid = await make_portfolio(client, h1)
    await client.get(f"/api/v1/portfolios/{pid}/risk", headers=h1)  # warm the price cache
    t = time.perf_counter()
    r = await client.get(f"/api/v1/portfolios/{pid}/risk", headers=h1)
    dt = time.perf_counter() - t
    assert r.status_code == 200, r.text
    j = r.json()
    for k in ("ann_vol", "sharpe", "max_drawdown", "beta_kse100", "concentration", "risk_contribution",
              "correlation", "var", "regime", "allocation"):
        assert k in j
    assert j["regime"]["regime"] in ("calm", "volatile", "stressed")
    assert j["var"]["var95_1d"] > 0 and dt < 1.0
    hist = await client.get(f"/api/v1/portfolios/{pid}/risk/history", headers=h1)
    h = hist.json()
    assert h[-1]["modeled"] is False and len(h) > 100 and all(x["modeled"] for x in h[:-1])  # 1 snapshot + backfill


async def test_stress_presets_and_custom(client, h1):
    pid = await make_portfolio(client, h1)
    presets = [s for s in (await client.get("/api/v1/scenarios", headers=h1)).json() if s["source"] == "preset"]
    assert len(presets) == 5
    r = await client.post(f"/api/v1/portfolios/{pid}/stress", json={"scenario_id": presets[0]["id"]}, headers=h1)
    assert r.status_code == 200
    assert set(r.json()["by_asset"]) >= {"HBL", "GOLD", "TBILL"}
    assert r.json()["by_asset"]["TBILL"]["pnl"] == 0
    both = await client.post(f"/api/v1/portfolios/{pid}/stress", json={}, headers=h1)
    assert both.status_code == 422
    adhoc = await client.post(f"/api/v1/portfolios/{pid}/stress", json={"shocks": {"kse100_pct": -10}}, headers=h1)
    assert adhoc.json()["pnl"] < 0
    out_of_range = await client.post(f"/api/v1/portfolios/{pid}/stress", json={"shocks": {"kse100_pct": -99}}, headers=h1)
    assert out_of_range.status_code == 422


async def test_var_backtest(client, h1):
    pid = await make_portfolio(client, h1)
    r = await client.get(f"/api/v1/portfolios/{pid}/var-backtest", headers=h1)
    assert r.status_code == 200 and r.json()["expected"] == 12.5


async def test_job_and_upload_flow(client, h1):
    pid = await make_portfolio(client, h1)
    r = await client.post(f"/api/v1/portfolios/{pid}/jobs", json={"type": "montecarlo"}, headers=h1)
    assert r.status_code == 202
    assert queue.get_queue().messages[-1]["job_id"] == r.json()["job_id"]
    assert (await client.get(f"/api/v1/jobs/{r.json()['job_id']}", headers=h1)).json()["status"] == "queued"
    assert (await client.get(f"/api/v1/jobs/{r.json()['job_id']}", headers=auth("user2"))).status_code == 404
    up = await client.post(f"/api/v1/portfolios/{pid}/uploads", headers=h1)
    assert up.json()["key"].startswith("uploads/") and up.json()["headers"]["x-amz-meta-job-id"] == str(up.json()["job_id"])
    assert (await client.post(f"/api/v1/portfolios/{pid}/jobs", json={"type": "nope"}, headers=h1)).status_code == 422
    assert storage.get_storage() is not None


async def test_limits_admin_and_loadtest(client, h1):
    pid = await make_portfolio(client, h1)
    r = await client.put(f"/api/v1/portfolios/{pid}/limits", json=[{"metric": "hhi", "threshold": 0.3}], headers=h1)
    assert r.json()["limits"][0]["metric"] == "hhi"
    assert (await client.get("/api/v1/admin/ingest-runs", headers=h1)).status_code == 403
    adm = auth("root", admin=True)
    assert (await client.get("/api/v1/admin/ingest-runs", headers=adm)).status_code == 200
    up = await client.post("/api/v1/admin/prices/uploads", json={"date": "2026-11-06"}, headers=adm)
    assert up.json()["key"] == "prices/manual/2026-11-06.csv"
    assert (await client.post("/api/v1/loadtest/burn")).status_code == 403
    assert (await client.post("/api/v1/loadtest/burn", headers={"X-Loadtest-Key": "k"})).status_code == 200


async def test_data_status_assets_and_opt_in(client, h1):
    ds = (await client.get("/api/v1/data-status", headers=h1)).json()
    assert ds["last_price_date"] == "2026-11-05"
    assets = (await client.get("/api/v1/assets", headers=h1)).json()
    assert len(assets) == 19 and all(a["last_close"] for a in assets)
    assert len((await client.get("/api/v1/assets/hbl/prices?from=2026-10-01", headers=h1)).json()) > 5
    assert (await client.get("/api/v1/assets/ZZZ/prices", headers=h1)).status_code == 404
    r = await client.patch("/api/v1/me", json={"alert_opt_in": True}, headers=h1)
    assert r.json()["alert_opt_in"] is True
    assert (await client.get("/api/v1/regime", headers=h1)).json()["latest"]["regime"]


async def test_whatif_and_narrative(client, h1):
    pid = await make_portfolio(client, h1)
    r = await client.post(f"/api/v1/portfolios/{pid}/whatif", json={"prompt": "Rupee falls 25% and KSE drops 10%"}, headers=h1)
    assert r.status_code == 200, r.text
    j = r.json()
    assert j["shocks"]["usdpkr_pct"] == 25 and j["shocks"]["kse100_pct"] == -10 and j["assumptions"]
    assert "pnl" in j["result"]
    too_long = await client.post(f"/api/v1/portfolios/{pid}/whatif", json={"prompt": "x" * 501}, headers=h1)
    assert too_long.status_code == 422
    n1 = await client.post(f"/api/v1/portfolios/{pid}/narrative", headers=h1)
    assert n1.status_code == 200 and n1.json()["cached"] is False and "Summary" in n1.json()["narrative"]
    n2 = await client.post(f"/api/v1/portfolios/{pid}/narrative", headers=h1)
    assert n2.json()["cached"] is True


def test_cloudfront_signed_url_verifies():
    import base64
    from urllib.parse import parse_qs, urlparse

    from app.services.storage import cloudfront_sign
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import padding, rsa

    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    pem = key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.TraditionalOpenSSL,
                            serialization.NoEncryption()).decode()
    url = cloudfront_sign("https://d111.cloudfront.net/reports/u/j.pdf", pem, "KABC", 1893456000)
    q = parse_qs(urlparse(url).query)
    assert q["Key-Pair-Id"] == ["KABC"] and q["Expires"] == ["1893456000"]
    sig = base64.b64decode(q["Signature"][0].replace("-", "+").replace("_", "=").replace("~", "/"))
    policy = ('{"Statement":[{"Resource":"https://d111.cloudfront.net/reports/u/j.pdf","Condition":'
              '{"DateLessThan":{"AWS:EpochTime":1893456000}}}]}').encode()
    key.public_key().verify(sig, policy, padding.PKCS1v15(), hashes.SHA1())  # raises if invalid


def test_real_bedrock_falls_back_when_primary_unavailable(monkeypatch):
    from app.services import bedrock
    from botocore.exceptions import ClientError

    calls = []

    class Stub:
        def converse(self, modelId, **kw):
            calls.append(modelId)
            if modelId == "primary":
                raise ClientError({"Error": {"Code": "ResourceNotFoundException", "Message": "no access"}}, "Converse")
            return {"output": {"message": {"content": [{"toolUse": {"input": {"kse100_pct": -5}}}]}}}

    b = bedrock.RealBedrock.__new__(bedrock.RealBedrock)
    b._c, b._models = Stub(), ["primary", "fallback"]
    assert b.interpret_scenario("x") == {"kse100_pct": -5} and calls == ["primary", "fallback"]
    b._models = ["primary"]
    import pytest
    with pytest.raises(bedrock.BedrockError):
        b.interpret_scenario("x")


async def test_opt_in_resubscribes_current_email(client, h1):
    from app.services import notify
    n = notify.get_notifier()
    await client.patch("/api/v1/me", json={"alert_opt_in": True}, headers=h1)
    n.subscriptions.clear()  # e.g. the first subscription went to an outdated address
    await client.patch("/api/v1/me", json={"alert_opt_in": True}, headers=h1)
    assert len(n.subscriptions) == 1  # re-ticking subscribes again instead of trusting the stored ARN


async def test_me_reports_alert_subscription(client, h1):
    await client.patch("/api/v1/me", json={"alert_opt_in": False}, headers=h1)  # state may carry over from other tests
    assert (await client.get("/api/v1/me", headers=h1)).json()["alert_subscription"] == "none"
    await client.patch("/api/v1/me", json={"alert_opt_in": True}, headers=h1)
    m = (await client.get("/api/v1/me", headers=h1)).json()
    assert m["alert_subscription"] == "confirmed" and "sns_subscription_arn" not in m
    await client.patch("/api/v1/me", json={"alert_opt_in": False}, headers=h1)
    assert (await client.get("/api/v1/me", headers=h1)).json()["alert_subscription"] == "none"


async def test_delete_account(client, h1):
    h2 = auth("victim")
    from app.db import get_engine
    from app.services import storage
    from sqlalchemy import text
    assert (await client.request("DELETE", "/api/v1/me", json={"confirm": "no"}, headers=h2)).status_code == 422
    assert (await client.request("DELETE", "/api/v1/me", headers=h2)).status_code == 422
    p1, p2 = await make_portfolio(client, h1), await make_portfolio(client, h2)
    r = await client.request("DELETE", "/api/v1/me", json={"confirm": "DELETE"}, headers=h2)
    assert r.status_code == 200 and r.json() == {"deleted": True}
    assert len(storage.get_storage().deleted) >= 2
    assert (await client.get(f"/api/v1/portfolios/{p2}", headers=h2)).status_code == 404
    assert (await client.get(f"/api/v1/portfolios/{p1}", headers=h1)).status_code == 200
    async with get_engine().connect() as c:
        assert (await c.execute(text("SELECT count(*) FROM prices"))).scalar() > 0
    assert (await client.get("/api/v1/me", headers=h2)).json()["alert_subscription"] == "none"  # fresh empty user
