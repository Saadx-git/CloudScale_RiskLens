import json

from csv_ingest.handler import parse as parse_holdings
from csv_ingest.handler import process as csv_process
from prices_ingest.handler import process
from shared.universe import HEADER, UNIVERSE

DAY = "2026-11-05"


def daily_csv(day=DAY, close=100.0, drop=(), overrides=None):
    lines = [HEADER]
    for t in UNIVERSE:
        if t in drop:
            continue
        c = (overrides or {}).get(t, close)
        lines.append(f"{day},{t},{c},{c},{c},{c},1000")
    return "\n".join(lines) + "\n"


def test_ingest_ok_then_duplicate_inserts_nothing(conn):
    sent = []
    r1 = process(conn, f"prices/daily/{DAY}.csv", daily_csv(), sent.append)
    assert r1["status"] == "ok" and r1["inserted"] == len(UNIVERSE) and len(sent) == 1
    assert sent[0]["type"] == "nightly" and sent[0]["as_of"] == DAY
    r2 = process(conn, f"prices/daily/{DAY}.csv", daily_csv(), sent.append)
    assert r2["inserted"] == 0 and len(sent) == 1  # no second nightly job
    assert conn.run("SELECT count(*) FROM ingest_runs")[0][0] == 2


def test_daily_file_with_too_many_missing_tickers_is_rejected(conn):
    r = process(conn, f"prices/daily/{DAY}.csv", daily_csv(drop=UNIVERSE[:5]), lambda m: None)
    assert r["status"] == "rejected" and conn.run("SELECT count(*) FROM prices")[0][0] == 0
    ok = process(conn, f"prices/daily/{DAY}.csv", daily_csv(drop=["KSE100"]), lambda m: None)
    assert ok["status"] == "ok"  # one missing ticker is tolerated


def test_corporate_action_guard_flags_big_stock_moves_only(conn):
    process(conn, "prices/daily/2026-11-04.csv", daily_csv("2026-11-04"), lambda m: None)
    process(conn, f"prices/daily/{DAY}.csv", daily_csv(overrides={"HBL": 130.0, "GOLD": 130.0, "MCB": 105.0}), lambda m: None)
    flagged = {r[0] for r in conn.run("SELECT a.ticker FROM prices p JOIN assets a ON a.id = p.asset_id WHERE p.suspect")}
    assert flagged == {"HBL"}


def test_backfill_chains_suspect_check_and_never_enqueues(conn):
    sent = []
    text = HEADER + "\n" + "\n".join(f"2026-10-0{d},HBL,{c},{c},{c},{c},1" for d, c in [(1, 100), (2, 101), (3, 150)]) + "\n"
    r = process(conn, "prices/backfill/2026.csv", text, sent.append)
    assert r["status"] == "ok" and sent == []
    assert conn.run("SELECT count(*) FROM prices WHERE suspect")[0][0] == 1


def test_bad_header_and_unknown_ticker(conn):
    assert process(conn, "prices/manual/x.csv", "a,b,c\n1,2,3\n", lambda m: None)["status"] == "rejected"
    text = HEADER + f"\n{DAY},ZZZ,1,1,1,1,1\n{DAY},HBL,1,1,1,1,1\n"
    r = process(conn, "prices/manual/x.csv", text, lambda m: None)
    assert r["status"] == "ok" and r["rejected"] == 1 and r["inserted"] == 1


def test_holdings_csv_parse():
    known = {"HBL", "OGDC"}
    rows, errs = parse_holdings("ticker,quantity,avg_cost\nhbl,10,100.5\nOGDC,5,\nZZZ,1,1\nHBL,2,2\nOGDC,-1,1\n", known)
    assert [r["ticker"] for r in rows] == ["HBL", "OGDC"] and rows[1]["avg_cost"] is None
    assert len(errs) == 3
    assert parse_holdings("a,b\n1,2\n", known)[1]


def test_holdings_csv_replaces_in_one_transaction_and_updates_job(conn):
    uid = conn.run("INSERT INTO users (cognito_sub, email) VALUES ('s', 'e') RETURNING id")[0][0]
    pid = conn.run("INSERT INTO portfolios (user_id, name) VALUES (:u, 'p') RETURNING id", u=uid)[0][0]
    jid = conn.run("INSERT INTO jobs (user_id, portfolio_id, type) VALUES (:u, :p, 'csv_import') RETURNING id", u=uid, p=pid)[0][0]
    key = f"uploads/{uid}/{pid}/x.csv"
    out = csv_process(conn, key, str(jid), 50, "ticker,quantity,avg_cost\nHBL,10,100\nOGDC,5,50\n")
    assert out == {"status": "done", "imported": 2}
    assert conn.run("SELECT count(*) FROM holdings")[0][0] == 2
    bad = csv_process(conn, key, str(jid), 50, "ticker,quantity,avg_cost\nZZZ,1,1\n")
    assert bad["status"] == "failed" and conn.run("SELECT count(*) FROM holdings")[0][0] == 2  # untouched
    assert json.loads(json.dumps(conn.run("SELECT status FROM jobs WHERE id = :j", j=jid)[0][0])) == "failed"
    stranger = csv_process(conn, f"uploads/{pid}/{pid}/x.csv", None, 50, "ticker,quantity,avg_cost\nHBL,1,1\n")
    assert stranger["status"] == "failed"


def test_market_api_returns_503_when_db_unreachable(monkeypatch):
    from market_api import handler as m

    def boom():
        raise OSError("db down")
    monkeypatch.setattr(m.db, "connect", boom)
    r = m.handler({}, None)
    assert r["statusCode"] == 503 and "market_unavailable" in r["body"]
