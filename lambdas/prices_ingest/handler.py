"""A4/A5/A6: validate a normalized prices CSV from S3 and upsert it into RDS."""
import csv
import io
import json
import os
import re
from datetime import date

from shared import db
from shared.universe import HEADER, UNIVERSE

MAX_MISSING_FRACTION = 0.20
SUSPECT_MOVE = 0.11  # +/-11% one-day move on a stock is flagged (corporate-action guard)
KEY_RE = re.compile(r"^prices/(daily|backfill|manual)/[^/]+\.csv$")
NUM = ("open", "high", "low", "close")


def parse_csv(text: str, assets: dict[str, dict]) -> tuple[list[dict], list[str]]:
    """Returns (valid rows, reject messages). Raises ValueError on a bad header."""
    reader = csv.reader(io.StringIO(text))
    header = next(reader, None)
    if header is None or ",".join(h.strip() for h in header) != HEADER:
        raise ValueError(f"bad header, expected {HEADER}")
    rows, rejects = [], []
    for n, r in enumerate(reader, start=2):
        if not r:
            continue
        try:
            d, t = date.fromisoformat(r[0].strip()), r[1].strip().upper()
            if t not in assets:
                rejects.append(f"line {n}: unknown ticker {t}")
                continue
            vals = {k: (float(v) if v.strip() else None) for k, v in zip(NUM, r[2:6])}
            if vals["close"] is None or vals["close"] <= 0:
                raise ValueError("close must be > 0")
            rows.append({"date": d, "ticker": t, **vals, "volume": int(float(r[6])) if r[6].strip() else None})
        except (ValueError, IndexError) as e:
            rejects.append(f"line {n}: {e}")
    return rows, rejects


def missing_too_many(rows: list[dict]) -> str | None:
    """Rule 2 (daily files): reject if more than 20% of universe tickers are missing for a date."""
    by_date: dict[date, set] = {}
    for r in rows:
        by_date.setdefault(r["date"], set()).add(r["ticker"])
    for d, tickers in by_date.items():
        missing = set(UNIVERSE) - tickers
        if len(missing) > MAX_MISSING_FRACTION * len(UNIVERSE):
            return f"{d}: {len(missing)} of {len(UNIVERSE)} tickers missing"
    return None


def flag_suspect(rows: list[dict], assets: dict, prev_close: dict[str, float]) -> None:
    """Rule 4: sets row['suspect'] for >11% one-day stock moves, chaining through the file's own dates."""
    last = dict(prev_close)
    for r in sorted(rows, key=lambda x: x["date"]):
        r["suspect"] = False
        if assets[r["ticker"]]["asset_class"] == "equity" and r["ticker"] in last:
            if abs(r["close"] / last[r["ticker"]] - 1) > SUSPECT_MOVE:
                r["suspect"] = True
        last[r["ticker"]] = r["close"]


def process(conn, key: str, text: str, enqueue) -> dict:
    source = KEY_RE.match(key).group(1)
    assets = {r["ticker"]: r for r in db.rows(conn, "SELECT id, ticker, asset_class FROM assets")}
    detail: dict = {}
    try:
        rows, rejects = parse_csv(text, assets)
    except ValueError as e:
        return _record(conn, key, source, None, 0, 0, "rejected", {"error": str(e)})
    if not rows:
        return _record(conn, key, source, None, 0, len(rejects), "rejected", {"error": "no valid rows", "rejects": rejects[:20]})
    price_date = max(r["date"] for r in rows)
    if source == "daily" and (why := missing_too_many(rows)):
        return _record(conn, key, source, price_date, 0, len(rejects), "rejected", {"error": why})

    first = min(r["date"] for r in rows)
    prev = {r["ticker"]: float(r["close"]) for r in db.rows(conn, """
        SELECT DISTINCT ON (a.ticker) a.ticker, p.close FROM prices p JOIN assets a ON a.id = p.asset_id
        WHERE p.date < :d ORDER BY a.ticker, p.date DESC""", d=first)}
    flag_suspect(rows, assets, prev)
    res = db.rows(conn, """
        INSERT INTO prices (asset_id, date, open, high, low, close, volume, suspect, source)
        SELECT * FROM unnest(CAST(:a AS int[]), CAST(:d AS date[]), CAST(:o AS numeric[]), CAST(:h AS numeric[]),
                             CAST(:l AS numeric[]), CAST(:c AS numeric[]), CAST(:v AS bigint[]),
                             CAST(:s AS boolean[]), CAST(:src AS text[]))
        ON CONFLICT (asset_id, date) DO UPDATE SET open = EXCLUDED.open, high = EXCLUDED.high, low = EXCLUDED.low,
            close = EXCLUDED.close, volume = EXCLUDED.volume, suspect = EXCLUDED.suspect, source = EXCLUDED.source
        RETURNING (xmax = 0) AS inserted""",
        a=[assets[r["ticker"]]["id"] for r in rows], d=[r["date"] for r in rows], o=[r["open"] for r in rows],
        h=[r["high"] for r in rows], l=[r["low"] for r in rows], c=[r["close"] for r in rows],
        v=[r["volume"] for r in rows], s=[r["suspect"] for r in rows], src=[source] * len(rows))
    inserted = sum(1 for r in res if r["inserted"])
    detail = {"rows": len(rows), "suspect": sum(r["suspect"] for r in rows), "rejects": rejects[:20]}
    out = _record(conn, key, source, price_date, inserted, len(rejects), "ok", detail)
    if source in ("daily", "manual") and inserted > 0:
        job_id = db.rows(conn, """INSERT INTO jobs (type, params) VALUES ('nightly', CAST(:p AS jsonb)) RETURNING id""",
                         p=json.dumps({"as_of": str(price_date)}))[0]["id"]
        enqueue({"job_id": str(job_id), "type": "nightly", "as_of": str(price_date)})
        out["job_id"] = str(job_id)
    return out


def _record(conn, key, source, price_date, inserted, rejected, status, detail) -> dict:
    conn.run("""INSERT INTO ingest_runs (s3_key, source, price_date, rows_inserted, rows_rejected, status, detail)
                VALUES (:k, :s, :d, :i, :r, :st, CAST(:de AS jsonb))""",
             k=key, s=source, d=price_date, i=inserted, r=rejected, st=status, de=json.dumps(detail, default=str))
    return {"key": key, "status": status, "inserted": inserted, "rejected": rejected, **detail}


def emit_metrics(results: list[dict]) -> None:
    """RiskLens/IngestStatus (count per status) and IngestRowsInserted; failures here must never fail the ingest."""
    try:
        import boto3

        cw = boto3.client("cloudwatch")
        data = [{"MetricName": "IngestStatus", "Dimensions": [{"Name": "Status", "Value": r["status"]}], "Value": 1,
                 "Unit": "Count"} for r in results]
        data += [{"MetricName": "IngestRowsInserted", "Value": sum(r.get("inserted", 0) for r in results), "Unit": "Count"}]
        cw.put_metric_data(Namespace="RiskLens", MetricData=data)
    except Exception as e:  # noqa: BLE001
        print("metric publish failed:", e)


def handler(event, context):
    import boto3

    s3, sqs = boto3.client("s3"), boto3.client("sqs")
    queue_url = os.environ["JOBS_QUEUE_URL"]
    enqueue = lambda m: sqs.send_message(QueueUrl=queue_url, MessageBody=json.dumps(m))  # noqa: E731
    conn = db.connect()
    try:
        results = []
        for rec in event["Records"]:
            bucket, key = rec["s3"]["bucket"]["name"], rec["s3"]["object"]["key"]
            if not KEY_RE.match(key):
                continue
            text = s3.get_object(Bucket=bucket, Key=key)["Body"].read().decode("utf-8-sig")
            results.append(process(conn, key, text, enqueue))
        emit_metrics(results)
        return results
    finally:
        conn.close()
