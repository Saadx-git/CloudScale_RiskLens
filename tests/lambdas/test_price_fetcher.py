from price_fetcher.handler import build_rows, fetch_kse100, is_holiday, parse_market_watch

COLS = ["symbol", "ldcp", "open", "high", "low", "close", "volume"]


def page(rows: dict, extra_cols: bool = True) -> str:
    th = "".join(f'<th data-name="{c}">{c}</th>' for c in COLS)
    body = ""
    for sym, (ldcp, o, h, low, c, v) in rows.items():
        cells = [sym, ldcp, o, h, low, c, v]
        body += "<tr>" + "".join(f'<td data-order="{x}">{x:,}</td>' if not isinstance(x, str) else f'<td data-order="{x}">{x}</td>'
                                 for x in cells) + "</tr>"
    return f'<table class="other"></table><table class="tbl"><thead><tr>{th}</tr></thead><tbody>{body}</tbody></table>'


ROWS = {"HBL": (200.0, 201.0, 205.5, 199.0, 204.25, 1500000), "FOO": (10.0, 10, 11, 9, 10.5, 100)}


def test_parse_reads_raw_data_order_values():
    t = parse_market_watch(page(ROWS))
    assert t["HBL"] == {"ldcp": 200.0, "open": 201.0, "high": 205.5, "low": 199.0, "close": 204.25, "volume": 1500000.0}
    assert "FOO" in t


def test_build_rows_keeps_universe_only_and_adds_tbill():
    rows = build_rows("2026-11-06", parse_market_watch(page(ROWS)), 45123.4, 281.5, 600000.0)
    tickers = [r.split(",")[1] for r in rows]
    assert tickers == ["HBL", "KSE100", "GOLD", "USDPKR", "TBILL"]
    assert rows[0] == "2026-11-06,HBL,201.0,205.5,199.0,204.25,1500000"


def test_missing_optional_feeds_are_skipped():
    tickers = [r.split(",")[1] for r in build_rows("2026-11-06", parse_market_watch(page(ROWS)), None, None, None)]
    assert tickers == ["HBL", "TBILL"]


def test_holiday_detection():
    a = parse_market_watch(page(ROWS))
    assert is_holiday(a, a) is True
    b = parse_market_watch(page({"HBL": (200.0, 201.0, 205.5, 199.0, 206.0, 1500000)}))
    assert is_holiday(b, a) is False
    assert is_holiday(a, None) is False


def test_kse100_regex():
    assert fetch_kse100('<div class="topIndices__item__name">KSE100</div><div class="topIndices__item__val">168,532.17</div>') == 168532.17
    assert fetch_kse100("<p>nothing here</p>") is None


# ---- real-data fixtures (trimmed from the live PSX pages) and the handler flow ----
from pathlib import Path  # noqa: E402

import price_fetcher.handler as ph  # noqa: E402
import pytest  # noqa: E402
from price_fetcher.handler import extract_req_id, parse_kse100  # noqa: E402
from shared.universe import STOCKS as UNI_STOCKS  # noqa: E402

FIX = Path(__file__).parent / "fixtures"
HOME = (FIX / "psx_home_sample.html").read_text()
MW = (FIX / "market_watch_sample.html").read_text()


def test_real_market_watch_sample_has_all_15_stocks():
    t = parse_market_watch(MW)
    assert all(s in t for s in UNI_STOCKS)
    assert t["HBL"]["close"] == 299.89 and t["HBL"]["volume"] == 1796206.0 and t["OGDC"]["high"] == 316.24


def test_req_id_and_market_date_come_from_the_homepage():
    assert extract_req_id(HOME) == "TEST-TOKEN_abc123"
    assert parse_kse100(HOME) == ("2026-11-06", 173886.68, True)
    early = HOME.replace("16:50:00", "14:05:00")
    assert parse_kse100(early)[2] is False
    assert parse_kse100('<div class="topIndices__item__name">KSE100</div><div class="topIndices__item__val">150,000.50</div>') == (None, 150000.5, True)
    with pytest.raises(ValueError):
        extract_req_id("<html>no token</html>")


class FakeS3:
    def __init__(self):
        self.objs = {}

    def put_object(self, Bucket, Key, Body, ContentType=None):  # noqa: N803
        self.objs[Key] = Body if isinstance(Body, bytes) else Body.encode()

    def head_object(self, Bucket, Key):  # noqa: N803
        from botocore.exceptions import ClientError

        if Key not in self.objs:
            raise ClientError({"Error": {"Code": "404", "Message": "nf"}}, "HeadObject")

    def list_objects_v2(self, Bucket, Prefix, MaxKeys=1000):  # noqa: N803
        hits = [k for k in self.objs if k.startswith(Prefix)][:MaxKeys]
        return {"Contents": [{"Key": k} for k in hits], "KeyCount": len(hits)}

    def get_object(self, Bucket, Key):  # noqa: N803
        import io

        return {"Body": io.BytesIO(self.objs[Key])}


@pytest.fixture
def fetcher(monkeypatch):
    s3, seen = FakeS3(), []
    monkeypatch.setenv("DATA_BUCKET", "b")
    monkeypatch.setattr("boto3.client", lambda name, **kw: s3)

    def fake_get(url, headers=None, tries=3):
        seen.append((url, dict(headers or {})))
        return (MW if url.endswith("/market-watch") else HOME).encode()

    monkeypatch.setattr(ph, "get_with_retry", fake_get)
    monkeypatch.setattr(ph, "fetch_fx", lambda: (277.24, 1_000_000.0))
    return s3, seen


def test_handler_writes_csv_with_site_token_then_skips_repeat(fetcher):
    s3, seen = fetcher
    r = ph.handler({}, None)
    assert r["status"] == "written" and r["date"] == "2026-11-06" and r["kse100"] and r["fx"]
    mw_headers = [h for u, h in seen if u.endswith("/market-watch")][0]
    assert mw_headers["X-Req-Id"] == "TEST-TOKEN_abc123" and mw_headers["X-Requested-With"] == "XMLHttpRequest"
    csv_text = s3.objs["prices/daily/2026-11-06.csv"].decode()
    assert csv_text.startswith("date,ticker,open,high,low,close,volume\n") and "2026-11-06,HBL,300.0,302.71,298.0,299.89,1796206" in csv_text
    assert "raw/2026-11-06/market-watch.html" in s3.objs
    assert ph.handler({}, None)["status"] == "already_loaded"  # weekend / holiday / duplicate run


def test_handler_waits_while_session_may_be_open(fetcher, monkeypatch):
    class Day:
        @staticmethod
        def now(tz):
            import datetime as dt

            return dt.datetime(2026, 11, 6, 12, 0, tzinfo=tz)

    monkeypatch.setattr(ph, "datetime", Day)
    s3, seen = fetcher
    monkeypatch.setattr(ph, "get_with_retry", lambda url, headers=None, tries=3: HOME.replace("16:50:00", "11:30:00").encode())
    assert ph.handler({}, None)["status"] == "market_open" and not s3.objs
