"""A3: parse an uploaded holdings CSV (ticker,quantity,avg_cost) and replace the portfolio's holdings."""
import csv
import io
import json

from shared import db

MAX_ROWS, MAX_BYTES = 100, 1_000_000


def parse(text: str, known: set[str]) -> tuple[list[dict], list[str]]:
    reader = csv.DictReader(io.StringIO(text))
    if [f.strip().lower() for f in (reader.fieldnames or [])][:2] != ["ticker", "quantity"]:
        return [], ["header must be: ticker,quantity,avg_cost"]
    rows, errors, seen = [], [], set()
    for n, r in enumerate(reader, start=2):
        if len(rows) + len(errors) >= MAX_ROWS:
            errors.append(f"more than {MAX_ROWS} rows")
            break
        t = (r.get("ticker") or "").strip().upper()
        try:
            q = float(r.get("quantity") or "")
            c = float(r["avg_cost"]) if (r.get("avg_cost") or "").strip() else None
        except ValueError:
            errors.append(f"line {n}: quantity/avg_cost must be numbers")
            continue
        if t not in known:
            errors.append(f"line {n}: unknown ticker {t or '(blank)'}")
        elif q <= 0:
            errors.append(f"line {n}: quantity must be > 0")
        elif t in seen:
            errors.append(f"line {n}: duplicate ticker {t}")
        else:
            seen.add(t)
            rows.append({"ticker": t, "quantity": q, "avg_cost": c})
    return rows, errors


def process(conn, key: str, job_id: str | None, size: int, text: str) -> dict:
    parts = key.split("/")  # uploads/{user_id}/{portfolio_id}/{uuid}.csv
    user_id, portfolio_id = parts[1], parts[2]
    errors: list[str] = []
    rows: list[dict] = []
    owner = db.rows(conn, "SELECT 1 AS ok FROM portfolios WHERE id = :p AND user_id = :u", p=portfolio_id, u=user_id)
    if not owner:
        errors = ["portfolio not found for this user"]
    elif size > MAX_BYTES:
        errors = ["file larger than 1 MB"]
    else:
        known = {r["ticker"] for r in db.rows(conn, "SELECT ticker FROM assets")}
        rows, errors = parse(text, known)
        if not rows and not errors:
            errors = ["no holdings found"]
    if not errors:
        conn.run("START TRANSACTION")
        try:
            conn.run("DELETE FROM holdings WHERE portfolio_id = :p", p=portfolio_id)
            for r in rows:
                conn.run("""INSERT INTO holdings (portfolio_id, asset_id, quantity, avg_cost)
                            SELECT :p, id, :q, :c FROM assets WHERE ticker = :t""",
                         p=portfolio_id, q=r["quantity"], c=r["avg_cost"], t=r["ticker"])
            conn.run("COMMIT")
        except Exception:
            conn.run("ROLLBACK")
            raise
    status = "failed" if errors else "done"
    result = {"errors": errors} if errors else {"imported": len(rows)}
    if job_id:
        conn.run("""UPDATE jobs SET status = :s, result = CAST(:r AS jsonb), error = :e, finished_at = now()
                    WHERE id = :j""", s=status, r=json.dumps(result), e="; ".join(errors)[:500] or None, j=job_id)
    return {"status": status, **result}


def handler(event, context):
    import boto3

    s3 = boto3.client("s3")
    conn = db.connect()
    try:
        out = []
        for rec in event["Records"]:
            bucket, key = rec["s3"]["bucket"]["name"], rec["s3"]["object"]["key"]
            head = s3.head_object(Bucket=bucket, Key=key)
            body = s3.get_object(Bucket=bucket, Key=key)["Body"].read(MAX_BYTES + 1).decode("utf-8-sig", "replace")
            out.append(process(conn, key, head.get("Metadata", {}).get("job-id"), head["ContentLength"], body))
        return out
    finally:
        conn.close()
