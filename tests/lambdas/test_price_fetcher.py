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
    assert fetch_kse100('<div>KSE100</div><span class="v">168,532.17</span>') == 168532.17
    assert fetch_kse100("<p>nothing here</p>") is None
