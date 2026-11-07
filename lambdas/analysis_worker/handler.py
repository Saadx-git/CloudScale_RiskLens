"""E2: SQS-driven jobs: nightly (regime, snapshots, alerts), montecarlo, stress_all, report."""
import faulthandler
import json
import os
import traceback

import pandas as pd
from shared import db, prices

from risk_engine import Ctx, compute_risk, load_config, monte_carlo_var, regime, stress, var_backtest

faulthandler.enable()  # a native crash then prints the Python stack to CloudWatch instead of a silent exit

LIMIT_METRICS = {
    # metric -> (value from a snapshot dict, breach test, label)
    "var95_1d_pct": (lambda s: s["var95_1d"] / s["market_value"] * 100, lambda v, t: v > t, "1-day VaR95 (% of value)"),
    "max_drawdown": (lambda s: s["max_drawdown"], lambda v, t: v <= -abs(t), "max drawdown"),
    "hhi": (lambda s: s["hhi"], lambda v, t: v > t, "concentration (HHI)"),
    "single_asset_weight": (lambda s: s["max_weight"], lambda v, t: v > t, "largest single holding weight"),
}



def _endpoint() -> str:
    # Terraform sets SAGEMAKER_ENDPOINT on all Lambdas; FORECAST_ENDPOINT overrides it (tests)
    return os.environ.get("FORECAST_ENDPOINT") or os.environ.get("SAGEMAKER_ENDPOINT", "")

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
        if db.rows(conn, "SELECT 1 AS x FROM alert_events WHERE limit_id = :l AND sent_at > greatest(now() - interval '24 hours', "
                   "(SELECT updated_at FROM alert_limits WHERE id = :l))",
                   l=lim["id"]):
            continue
        msg_id = publish(f"RiskLens alert: {label}", f"Your limit on {label} was breached: value {value:.4f}, "
                         f"limit {threshold:.4f}. Analytical output, not investment advice.", str(user_id))
        conn.run("INSERT INTO alert_events (limit_id, value, sns_message_id) VALUES (:l, :v, :m)",
                 l=lim["id"], v=value, m=msg_id)
        sent.append({"limit_id": lim["id"], "metric": lim["metric"], "value": value})
    return sent


def _sagemaker_invoke(csv_body: str) -> list[float]:
    import re

    import boto3

    r = boto3.client("sagemaker-runtime").invoke_endpoint(EndpointName=_endpoint(), ContentType="text/csv", Body=csv_body)
    return [float(x) for x in re.split(r"[,\s]+", r["Body"].read().decode().strip()) if x]  # newline- or comma-separated


def run_forecast(conn, px: pd.DataFrame, as_of, invoke, feats=None, meta=None) -> int:
    """C1: one endpoint call (18 series x 2 horizons) -> upsert forecasts. Returns rows written."""
    import numpy as np

    if feats is None:
        from ml import features as feats
    if meta is None:
        from pathlib import Path

        meta = json.loads((Path(feats.__file__).parent / "artifacts" / "forecast_meta.json").read_text())

    def z(name, h):
        try:
            return float(meta[name][str(h)])
        except (KeyError, TypeError):
            return float(meta["bands"][str(h)][name])

    vol = db.rows(conn, "SELECT a.ticker, p.date, p.volume FROM prices p JOIN assets a ON a.id = p.asset_id WHERE p.volume IS NOT NULL")
    volume = None
    if vol:
        v = pd.DataFrame(vol)
        v["volume"] = v["volume"].astype(float)
        days = sorted(v["date"].unique())
        v["day"] = v["date"].map({d: i for i, d in enumerate(days)})
        volume = v.pivot(index="day", columns="ticker", values="volume").sort_index()
        volume.index = prices._date_index(days)
    rows = feats.inference_rows(px, as_of, volume)
    r = invoke(feats.to_csv_lines(rows))
    if len(r) != len(rows):
        raise ValueError(f"expected {len(rows)} predictions, got {len(r)}")
    ids = {x["ticker"]: x["id"] for x in db.rows(conn, "SELECT id, ticker FROM assets")}
    version = str(meta.get("model_version") or "xgb-v1")
    n = 0
    for (series, h), pred, close, v21 in zip(rows.index, r, rows["close"], rows["vol_21"]):
        sd = float(v21) * float(np.sqrt(h / 252))
        conn.run("""INSERT INTO forecasts (asset_id, as_of, horizon_days, p10, p50, p90, model_version)
                    VALUES (:a, :d, :h, :p10, :p50, :p90, :v)
                    ON CONFLICT (asset_id, as_of, horizon_days, model_version) DO UPDATE SET
                    p10 = EXCLUDED.p10, p50 = EXCLUDED.p50, p90 = EXCLUDED.p90, created_at = now()""",
                 a=ids[series], d=pd.Timestamp(as_of).date(), h=int(h), v=version,
                 p10=float(close * np.exp(pred + z("z10", h) * sd)), p50=float(close * np.exp(pred)),
                 p90=float(close * np.exp(pred + z("z90", h) * sd)))
        n += 1
    return n


def forecast_step(conn, px, as_of, invoke=None, feats=None, meta=None) -> dict:
    """Never raises: a forecast failure must not fail the nightly job (logged + ForecastFailures metric)."""
    if invoke is None:
        if not _endpoint():
            return {"skipped": True}
        invoke = _sagemaker_invoke
    try:
        return {"rows": run_forecast(conn, px, as_of, invoke, feats, meta)}
    except Exception as e:  # noqa: BLE001
        traceback.print_exc()
        try:
            import boto3

            boto3.client("cloudwatch").put_metric_data(Namespace="RiskLens", MetricData=[{"MetricName": "ForecastFailures", "Value": 1, "Unit": "Count"}])
        except Exception:  # noqa: BLE001
            pass
        return {"error": f"{type(e).__name__}: {e}"[:300]}


def run_nightly(conn, params: dict, publish, cfg, invoke=None, feats=None, fmeta=None) -> dict:
    px, suspect, meta = prices.load_matrix(conn)
    as_of = pd.Timestamp(params.get("as_of") or px.index[-1])
    out = {"as_of": str(as_of.date()), "snapshots": 0, "alerts": 0, "errors": []}
    reg = regime(px, as_of, cfg)
    conn.run("""INSERT INTO regime_history (date, regime, kse_vol_20, thresholds) VALUES (:d, :r, :v, CAST(:t AS jsonb))
                ON CONFLICT (date) DO UPDATE SET regime = EXCLUDED.regime, kse_vol_20 = EXCLUDED.kse_vol_20,
                thresholds = EXCLUDED.thresholds""",
             d=as_of.date(), r=reg["regime"], v=reg["kse_vol_20"], t=db.jdump(reg["thresholds"]))
    out["regime"] = reg["regime"]
    for p in db.rows(conn, "SELECT DISTINCT p.id, p.user_id FROM portfolios p JOIN holdings h ON h.portfolio_id = p.id"):
        try:
            holdings = prices.load_holdings(conn, p["id"])
            r = compute_risk(holdings, px, as_of, cfg, meta, suspect)
            save_snapshot(conn, p["id"], r)
            out["snapshots"] += 1
            out["alerts"] += len(check_alerts(conn, p["id"], p["user_id"], snapshot_values(r), publish))
        except ValueError as e:  # e.g. not enough history for this portfolio
            out["errors"].append(f"{p['id']}: {e}")
    out["forecast"] = forecast_step(conn, px, as_of, invoke, feats, fmeta)  # last, so it can never block snapshots/alerts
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


NARRATIVE_SYSTEM = """You are a portfolio risk analyst writing for a retail investor in Pakistan.
Use ONLY the numbers in the provided JSON. Never invent figures. Format money as PKR with thousands separators.
Write 180-250 words in four short sections with these headings:
Summary; Where the risk comes from; Scenarios and forecasts; What to watch.
Forecasts are uncertain ranges, not predictions to act on. Do not recommend buying or selling any security."""


def bedrock_narrate(summary: dict) -> tuple[str, int, int]:
    import boto3

    client = boto3.client("bedrock-runtime")
    models = [m for m in (os.environ.get("BEDROCK_MODEL_ID"), os.environ.get("BEDROCK_FALLBACK_MODEL_ID", "us.amazon.nova-lite-v1:0")) if m]
    r, last = None, None
    for model in models:  # primary first; fall back if the account cannot use it
        try:
            r = client.converse(modelId=model, system=[{"text": NARRATIVE_SYSTEM}],
                                messages=[{"role": "user", "content": [{"text": db.jdump(summary)}]}],
                                inferenceConfig={"maxTokens": 700, "temperature": 0.3})
            break
        except Exception as e:  # noqa: BLE001
            code = getattr(e, "response", {}).get("Error", {}).get("Code", "")
            if code not in ("ResourceNotFoundException", "AccessDeniedException", "ValidationException", "ModelNotReadyException"):
                raise
            last = e
    if r is None:
        raise RuntimeError(f"no Bedrock model available: {last}")
    u = r.get("usage", {})
    return r["output"]["message"]["content"][0]["text"], u.get("inputTokens", 0), u.get("outputTokens", 0)


def _fmt_limit(metric: str, v: float) -> str:
    return f"{v:.2f}%" if metric == "var95_1d_pct" else f"{v * 100:.1f}%" if metric in ("max_drawdown", "single_asset_weight") else f"{v:.3f}"


def report_extras(conn, job: dict, risk: dict, px, suspect, meta, holdings: dict, cfg) -> dict:
    """Everything the PDF shows beyond the snapshot. Each part is optional: a failure leaves it out, never fails the report."""
    from pathlib import Path

    x: dict = {}
    pid, as_of = job["portfolio_id"], pd.Timestamp(risk["as_of"])

    def part(name, fn):
        try:
            x[name] = fn()
        except Exception:  # noqa: BLE001
            traceback.print_exc()

    def hold():
        names = {r["ticker"]: r for r in db.rows(conn, """SELECT a.ticker, a.name, a.sector, h.avg_cost FROM holdings h
            JOIN assets a ON a.id = h.asset_id WHERE h.portfolio_id = :p""", p=pid)}
        out = []
        for t, q in holdings.items():
            price = float(px[t].ffill().loc[:as_of].iloc[-1])
            cost = float(names[t]["avg_cost"]) if names[t]["avg_cost"] is not None else None
            rc = risk["risk_contribution"].get(t, {})
            out.append({"ticker": t, "name": names[t]["name"], "sector": names[t]["sector"] or meta.get(t, {}).get("asset_class"),
                        "qty": q, "avg_cost": cost, "price": price, "value": price * q, "weight": risk["allocation"]["ticker"].get(t, 0.0),
                        "pnl": (price - cost) * q if cost else None, "pnl_pct": (price / cost - 1) * 100 if cost else None,
                        "risk_share": rc.get("risk_share")})
        return sorted(out, key=lambda h: -h["value"])

    def history():
        v = (px[list(holdings)].loc[:as_of].ffill().tail(cfg.lookback_days + 1) * pd.Series(holdings)).sum(axis=1)
        return [(str(d.date()), float(val)) for d, val in v.items()]

    def stress_latest():
        rows = db.rows(conn, """SELECT DISTINCT ON (sr.scenario_id) sc.name, sr.pnl, sr.pnl_pct, sr.by_asset FROM stress_results sr
            JOIN scenarios sc ON sc.id = sr.scenario_id WHERE sr.portfolio_id = :p ORDER BY sr.scenario_id, sr.run_at DESC""", p=pid)
        return [{**r, "pnl": float(r["pnl"]), "pnl_pct": float(r["pnl_pct"])} for r in rows]

    def alerts():
        snap = snapshot_values(risk)
        limits = []
        for lim in db.rows(conn, "SELECT id, metric, threshold FROM alert_limits WHERE portfolio_id = :p AND active ORDER BY id", p=pid):
            getter, breached, label = LIMIT_METRICS[lim["metric"]]
            val, thr = float(getter(snap)), float(lim["threshold"])
            limits.append({"label": label, "threshold": _fmt_limit(lim["metric"], thr), "value": _fmt_limit(lim["metric"], val),
                           "breached": bool(breached(val, thr))})
        events = db.rows(conn, """SELECT e.value, e.sent_at, l.metric FROM alert_events e JOIN alert_limits l ON l.id = e.limit_id
            WHERE l.portfolio_id = :p ORDER BY e.sent_at DESC LIMIT 10""", p=pid)
        pkt = pd.Timedelta(hours=5)
        return {"limits": limits, "events": [{"when": f"{pd.Timestamp(e['sent_at']).tz_localize(None) + pkt:%d %b %Y %H:%M}",
                                              "label": LIMIT_METRICS[e["metric"]][2], "value": _fmt_limit(e["metric"], float(e["value"]))}
                                             for e in events]}

    def forecasts():
        rows = db.rows(conn, """SELECT DISTINCT ON (a.ticker, f.horizon_days) a.ticker, f.horizon_days, f.p10, f.p50, f.p90, f.model_version
            FROM forecasts f JOIN assets a ON a.id = f.asset_id WHERE a.ticker = ANY(CAST(:t AS text[]))
            ORDER BY a.ticker, f.horizon_days, f.as_of DESC, f.created_at DESC""", t=list(holdings))
        by: dict = {}
        for r in rows:
            d = by.setdefault(r["ticker"], {"ticker": r["ticker"], "model_version": r["model_version"],
                                            "last": float(px[r["ticker"]].ffill().loc[:as_of].iloc[-1])})
            d[int(r["horizon_days"])] = {k: float(r[k]) for k in ("p10", "p50", "p90")}
        return [by[t] for t in holdings if t in by]

    def evaluation():
        from ml import features

        return json.loads((Path(features.__file__).parent / "artifacts" / "eval.json").read_text())

    def coverage():
        idx = px[list(holdings)].dropna(how="all").index
        return {"start": str(idx[0].date()), "end": str(as_of.date()), "n_days": len(idx[idx <= as_of])}

    part("owner_email", lambda: db.rows(conn, "SELECT email FROM users WHERE id = :u", u=job["user_id"])[0]["email"])
    part("holdings", hold)
    part("history", history)
    part("stress", stress_latest)
    part("alerts", alerts)
    part("forecasts", forecasts)
    part("eval", evaluation)
    part("coverage", coverage)
    part("backtest", lambda: var_backtest(Ctx(holdings, px, as_of, cfg, suspect, meta)))
    return x


def run_report(conn, job: dict, cfg, put_object, narrate, publish) -> dict:
    from shared.report_pdf import build_pdf

    px, suspect, meta = prices.load_matrix(conn)
    holdings = prices.load_holdings(conn, job["portfolio_id"])
    risk = compute_risk(holdings, px, px.index[-1], cfg, meta, suspect)
    save_snapshot(conn, job["portfolio_id"], risk)
    snap = db.rows(conn, "SELECT id, mc_var95_21d, mc_var99_21d FROM risk_snapshots WHERE portfolio_id = :p AND as_of = :d",
                   p=job["portfolio_id"], d=pd.Timestamp(risk["as_of"]).date())[0]
    stress_rows = db.rows(conn, """SELECT sc.name, sr.pnl, sr.pnl_pct FROM stress_results sr
        JOIN scenarios sc ON sc.id = sr.scenario_id WHERE sr.portfolio_id = :p ORDER BY sr.run_at DESC LIMIT 5""", p=job["portfolio_id"])
    mc = {"var95": float(snap["mc_var95_21d"]), "var99": float(snap["mc_var99_21d"])} if snap["mc_var95_21d"] is not None else None
    cached = db.rows(conn, "SELECT narrative FROM ai_reports WHERE snapshot_id = :s ORDER BY id DESC LIMIT 1", s=snap["id"])
    if cached:
        narrative = cached[0]["narrative"]
    else:
        rc = sorted(risk["risk_contribution"].items(), key=lambda kv: -kv[1]["risk_share"])[:5]
        summary = {"market_value": risk["allocation"]["market_value"], "ann_vol": risk["ann_vol"], "sharpe": risk["sharpe"],
                   "beta_kse100": risk["beta_kse100"], "max_drawdown": risk["max_drawdown"], **risk["var"],
                   "regime": (risk.get("regime") or {}).get("regime"), "mc": mc,
                   "top_risk_contributors": [{"ticker": t, **v} for t, v in rc], "sector_weights": risk["allocation"]["sector"],
                   "recent_stress_results": stress_rows}
        narrative, tin, tout = narrate(summary)
        conn.run("INSERT INTO ai_reports (snapshot_id, model_id, narrative, input_tokens, output_tokens) VALUES (:s, 'bedrock', :n, :i, :o)",
                 s=snap["id"], n=narrative, i=tin, o=tout)
    name = db.rows(conn, "SELECT name FROM portfolios WHERE id = :p", p=job["portfolio_id"])[0]["name"]
    pdf = build_pdf(name, risk, stress_rows, narrative, mc, report_extras(conn, job, risk, px, suspect, meta, holdings, cfg))
    key = f"reports/{job['user_id']}/{job['id']}.pdf"
    put_object(key, pdf)
    conn.run("UPDATE jobs SET s3_key = :k WHERE id = :j", k=key, j=job["id"])
    publish("RiskLens report ready", f"Your risk report for {name} is ready. Open the Report page in RiskLens to download it.",
            str(job["user_id"]))
    return {"s3_key": key, "bytes": len(pdf)}


def process_job(conn, msg: dict, publish, cfg, put_object=None, narrate=None) -> dict:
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
        elif job["type"] == "report":
            def _put(key, body):
                import boto3

                boto3.client("s3").put_object(Bucket=os.environ["REPORTS_BUCKET"], Key=key, Body=body, ContentType="application/pdf")

            result = run_report(conn, job, cfg, put_object or _put, narrate or bedrock_narrate, publish)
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
