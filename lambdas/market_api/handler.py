"""E4: public market summary (no auth)."""
import json

from shared import db


def build_summary(conn) -> dict:
    last = db.rows(conn, "SELECT max(date) AS d FROM prices")[0]["d"]
    if last is None:
        return {"as_of": None, "regime": None, "kse100": None, "top_movers": [], "forecasts_21d": {}}
    moves = db.rows(conn, """
        WITH l AS (SELECT p.asset_id, p.date, p.close,
                          lag(p.close) OVER (PARTITION BY p.asset_id ORDER BY p.date) AS prev
                   FROM prices p WHERE p.date >= CAST(:d AS date) - 10)
        SELECT a.ticker, a.asset_class, l.close, (l.close / l.prev - 1) * 100 AS change_pct
        FROM l JOIN assets a ON a.id = l.asset_id WHERE l.date = CAST(:d AS date) AND l.prev IS NOT NULL""", d=last)
    stocks = sorted((m for m in moves if m["asset_class"] == "equity"), key=lambda m: m["change_pct"])
    fmt = lambda m: {"ticker": m["ticker"], "close": float(m["close"]), "change_pct": round(float(m["change_pct"]), 2)}  # noqa: E731
    kse = next((m for m in moves if m["ticker"] == "KSE100"), None)
    reg = db.rows(conn, "SELECT regime FROM regime_history ORDER BY date DESC LIMIT 1")
    fc = db.rows(conn, """SELECT DISTINCT ON (a.ticker) a.ticker, f.p50 FROM forecasts f JOIN assets a ON a.id = f.asset_id
                          WHERE f.horizon_days = 21 AND a.asset_class = 'equity' ORDER BY a.ticker, f.as_of DESC""")
    return {"as_of": str(last), "regime": reg[0]["regime"] if reg else None,
            "kse100": fmt(kse) if kse else None,
            "top_movers": {"up": [fmt(m) for m in stocks[::-1][:5]], "down": [fmt(m) for m in stocks[:5]]},
            "forecasts_21d": {r["ticker"]: float(r["p50"]) for r in fc}}


def handler(event, context):
    try:
        conn = db.connect()
    except Exception as e:  # noqa: BLE001 - DB paused or unreachable: a public card should degrade, not crash
        print("market-api: database unavailable:", repr(e))
        return {"statusCode": 503, "headers": {"Content-Type": "application/json", "Cache-Control": "no-store"},
                "body": json.dumps({"error": {"code": "market_unavailable", "message": "Market data is temporarily unavailable"}})}
    try:
        body = build_summary(conn)
    finally:
        conn.close()
    return {"statusCode": 200, "headers": {"Content-Type": "application/json", "Cache-Control": "max-age=60"},
            "body": json.dumps(body)}
