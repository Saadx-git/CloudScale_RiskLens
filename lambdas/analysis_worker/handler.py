"""E2: SQS-driven jobs: nightly (regime, snapshots, alerts), montecarlo, stress_all, report."""
import json
import os
import traceback

import pandas as pd
from shared import db, prices

from risk_engine import Ctx, compute_risk, load_config, monte_carlo_var, regime, stress

LIMIT_METRICS = {
    # metric -> (value from a snapshot dict, breach test, label)
    "var95_1d_pct": (lambda s: s["var95_1d"] / s["market_value"] * 100, lambda v, t: v > t, "1-day VaR95 (% of value)"),
    "max_drawdown": (lambda s: s["max_drawdown"], lambda v, t: v <= -abs(t), "max drawdown"),
    "hhi": (lambda s: s["hhi"], lambda v, t: v > t, "concentration (HHI)"),
    "single_asset_weight": (lambda s: s["max_weight"], lambda v, t: v > t, "largest single holding weight"),
}


def snapshot_values(r: dict) -> dict:
    return {"market_value": r["allocation"]["market_value"], "var95_1d": r["var"]["var95_1d"],
            "max_drawdown": r["max_drawdown"], "hhi": r["concentration"]["hhi"],
            "max_weight": max(r["allocation"]["ticker"].values())}


def save_snapshot(conn, portfolio_id, r: dict) -> None:
    v = r["var"]
    metrics = {"weights": r["allocation"]["ticker"], "sector": r["allocation"]["sector"],
               "asset_class": r["allocation"]["asset_class"], "correlation": r["correlation"],
               "risk_contribution": r["risk_contribution"], "concentration": r["concentration"]}
    conn.run("""
        INSERT INTO risk_snapshots (portfolio_id, as_of, market_value, ann_vol, sharpe, max_drawdown, beta_kse100,
            hhi, var95_1d, var99_1d, es95_1d, regime, metrics)
        VALUES (:p, :d, :mv, :vol, :sh, :mdd, :beta, :hhi, :v95, :v99, :es, :reg, CAST(:m AS jsonb))
        ON CONFLICT (portfolio_id, as_of) DO UPDATE SET market_value = EXCLUDED.market_value,
            ann_vol = EXCLUDED.ann_vol, sharpe = EXCLUDED.sharpe, max_drawdown = EXCLUDED.max_drawdown,
            beta_kse100 = EXCLUDED.beta_kse100, hhi = EXCLUDED.hhi, var95_1d = EXCLUDED.var95_1d,
            var99_1d = EXCLUDED.var99_1d, es95_1d = EXCLUDED.es95_1d, regime = EXCLUDED.regime,
            metrics = EXCLUDED.metrics""",
             p=portfolio_id, d=pd.Timestamp(r["as_of"]).date(), mv=r["allocation"]["market_value"], vol=r["ann_vol"],
             sh=r["sharpe"], mdd=r["max_drawdown"], beta=r["beta_kse100"], hhi=r["concentration"]["hhi"],
             v95=v["var95_1d"], v99=v["var99_1d"], es=v["es95_1d"], reg=(r.get("regime") or {}).get("regime"),
             m=db.jdump(metrics))


def check_alerts(conn, portfolio_id, user_id, snap: dict, publish) -> list[dict]:
    """Publish one SNS message per breached limit unless one was sent in the last 24 h."""
    sent = []
    for lim in db.rows(conn, "SELECT id, metric, threshold FROM alert_limits WHERE portfolio_id = :p AND active",
                       p=portfolio_id):
        getter, breached, label = LIMIT_METRICS[lim["metric"]]
        value, threshold = float(getter(snap)), float(lim["threshold"])
        if not breached(value, threshold):
            continue
        if db.rows(conn, "SELECT 1 AS x FROM alert_events WHERE limit_id = :l AND sent_at > now() - interval '24 hours'",
                   l=lim["id"]):
            continue
        msg_id = publish(f"RiskLens alert: {label}", f"Your limit on {label} was breached: value {value:.4f}, "
                         f"limit {threshold:.4f}. Analytical output, not investment advice.", str(user_id))
        conn.run("INSERT INTO alert_events (limit_id, value, sns_message_id) VALUES (:l, :v, :m)",
                 l=lim["id"], v=value, m=msg_id)
        sent.append({"limit_id": lim["id"], "metric": lim["metric"], "value": value})
    return sent


def run_nightly(conn, params: dict, publish, cfg) -> dict:
    px, suspect, meta = prices.load_matrix(conn)
    as_of = pd.Timestamp(params.get("as_of") or px.index[-1])
    out = {"as_of": str(as_of.date()), "snapshots": 0, "alerts": 0, "errors": []}
    reg = regime(px, as_of, cfg)
    conn.run("""INSERT INTO regime_history (date, regime, kse_vol_20, thresholds) VALUES (:d, :r, :v, CAST(:t AS jsonb))
                ON CONFLICT (date) DO UPDATE SET regime = EXCLUDED.regime, kse_vol_20 = EXCLUDED.kse_vol_20,
                thresholds = EXCLUDED.thresholds""",
             d=as_of.date(), r=reg["regime"], v=reg["kse_vol_20"], t=db.jdump(reg["thresholds"]))
    out["regime"] = reg["regime"]
    # forecast step (C1) is added in bolt 8 once the SageMaker endpoint exists
    for p in db.rows(conn, "SELECT DISTINCT p.id, p.user_id FROM portfolios p JOIN holdings h ON h.portfolio_id = p.id"):
        try:
            holdings = prices.load_holdings(conn, p["id"])
            r = compute_risk(holdings, px, as_of, cfg, meta, suspect)
            save_snapshot(conn, p["id"], r)
            out["snapshots"] += 1
            out["alerts"] += len(check_alerts(conn, p["id"], p["user_id"], snapshot_values(r), publish))
        except ValueError as e:  # e.g. not enough history for this portfolio
            out["errors"].append(f"{p['id']}: {e}")
    return out


def run_montecarlo(conn, job: dict, cfg) -> dict:
    px, suspect, meta = prices.load_matrix(conn)
    holdings = prices.load_holdings(conn, job["portfolio_id"])
    as_of = px.index[-1]
    ctx = Ctx(holdings, px, as_of, cfg, suspect, meta)
    label = (db.rows(conn, "SELECT regime FROM regime_history ORDER BY date DESC LIMIT 1") or [{"regime": "calm"}])[0]["regime"]
    res = monte_carlo_var(ctx, regime=label)
    save_snapshot(conn, job["portfolio_id"], compute_risk(holdings, px, as_of, cfg, meta, suspect))
    conn.run("UPDATE risk_snapshots SET mc_var95_21d = :a, mc_var99_21d = :b WHERE portfolio_id = :p AND as_of = :d",
             a=res["var95"], b=res["var99"], p=job["portfolio_id"], d=as_of.date())
    return res


def run_stress_all(conn, job: dict, cfg) -> dict:
    px, suspect, meta = prices.load_matrix(conn)
    ctx = Ctx(prices.load_holdings(conn, job["portfolio_id"]), px, px.index[-1], cfg, suspect, meta)
    results = []
    for sc in db.rows(conn, "SELECT id, name, shocks FROM scenarios WHERE user_id IS NULL OR user_id = :u ORDER BY id",
                      u=job["user_id"]):
        res = stress(ctx, sc["shocks"])
        conn.run("""INSERT INTO stress_results (portfolio_id, scenario_id, pnl, pnl_pct, by_asset)
                    VALUES (:p, :s, :pnl, :pct, CAST(:b AS jsonb))""",
                 p=job["portfolio_id"], s=sc["id"], pnl=res["pnl"], pct=res["pnl_pct"], b=db.jdump(res["by_asset"]))
        results.append({"scenario": sc["name"], "pnl": res["pnl"], "pnl_pct": res["pnl_pct"]})
    return {"scenarios": results}


def process_job(conn, msg: dict, publish, cfg) -> dict:
    job_id = msg.get("job_id")
    if not job_id:  # e.g. `make nightly`: create the system job row on the fly
        job_id = str(db.rows(conn, "INSERT INTO jobs (type, params) VALUES ('nightly', CAST(:p AS jsonb)) RETURNING id",
                             p=db.jdump({"as_of": msg.get("as_of")}))[0]["id"])
    row = db.rows(conn, "SELECT id, type, user_id, portfolio_id, params FROM jobs WHERE id = :j", j=job_id)
    if not row:
        raise ValueError(f"unknown job {job_id}")
    job = row[0]
    conn.run("UPDATE jobs SET status = 'running' WHERE id = :j", j=job_id)
    try:
        if job["type"] == "nightly":
            result = run_nightly(conn, {**(job["params"] or {}), **{k: v for k, v in msg.items() if k == "as_of"}}, publish, cfg)
        elif job["type"] == "montecarlo":
            result = run_montecarlo(conn, job, cfg)
        elif job["type"] == "stress_all":
            result = run_stress_all(conn, job, cfg)
        else:
            raise NotImplementedError(f"job type {job['type']} is not available yet")
    except Exception as e:
        conn.run("UPDATE jobs SET status = 'failed', error = :e, finished_at = now() WHERE id = :j",
                 e=f"{type(e).__name__}: {e}"[:500], j=job_id)
        raise
    conn.run("UPDATE jobs SET status = 'done', result = CAST(:r AS jsonb), finished_at = now() WHERE id = :j",
             r=db.jdump(result), j=job_id)
    return result


def handler(event, context):
    import boto3

    sns = boto3.client("sns")
    topic = os.environ["ALERTS_TOPIC_ARN"]

    def publish(subject, message, user_id):
        return sns.publish(TopicArn=topic, Subject=subject[:100], Message=message,
                           MessageAttributes={"user_id": {"DataType": "String", "StringValue": user_id}})["MessageId"]

    cfg = load_config()
    failures = []
    conn = db.connect()
    try:
        for rec in event["Records"]:
            try:
                process_job(conn, json.loads(rec["body"]), publish, cfg)
            except Exception:
                traceback.print_exc()
                failures.append({"itemIdentifier": rec["messageId"]})
    finally:
        conn.close()
    return {"batchItemFailures": failures}
