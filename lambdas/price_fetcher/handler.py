"""A4: scrape PSX Market Watch after close, add KSE-100 / gold / USDPKR, write raw HTML + normalized CSV to S3."""
import gzip
import json
import os
import re
import time
import urllib.request
from datetime import datetime, timedelta, timezone

from shared.universe import HEADER, STOCKS, TBILL_PRICE

PSX = "https://dps.psx.com.pk"
UA = "Mozilla/5.0 (X11; Linux x86_64; rv:155.0) Gecko/20100101 Firefox/155.0"
PKT = timezone(timedelta(hours=5))
MIN_FINAL_MINUTE = 16 * 60 + 30  # index timestamps before 16:30 PKT on the trading day mean the session may still be open


def http_get(url: str, headers: dict | None = None, timeout: int = 25) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "*/*", "Accept-Language": "en-US,en;q=0.9",
                                               "Accept-Encoding": "gzip", **(headers or {})})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        data = r.read()
        return gzip.decompress(data) if r.headers.get("Content-Encoding") == "gzip" else data


def get_with_retry(url: str, headers: dict | None = None, tries: int = 3) -> bytes:
    for i in range(tries):
        try:
            return http_get(url, headers)
        except Exception:
            if i == tries - 1:
                raise
            time.sleep(2 * (i + 1))
    raise RuntimeError("unreachable")


def extract_req_id(home_html: str) -> str:
    """The portal's own script sends window.__ps._k as the X-Req-Id header on every data request."""
    m = re.search(r'__ps\s*=\s*\{[^}]*"_k"\s*:\s*"([^"]+)"', home_html)
    if not m:
        raise ValueError("X-Req-Id token (window.__ps._k) not found on the portal homepage")
    return m.group(1)


def parse_market_watch(html: str) -> dict[str, dict]:
    """{symbol: {ldcp, open, high, low, close, volume}} for every row of the market-watch table."""
    from bs4 import BeautifulSoup

    soup = BeautifulSoup(html, "html.parser")
    for table in soup.select("table.tbl"):
        names = [th.get("data-name") for th in table.select("thead th")]
        if {"symbol", "ldcp", "open", "high", "low", "close", "volume"} <= set(names):
            break
    else:
        raise ValueError("market-watch table not found")
    out = {}
    for tr in table.select("tbody tr"):
        tds = tr.find_all("td")
        if len(tds) != len(names):
            continue
        cells = dict(zip(names, tds))
        sym = (cells["symbol"].get("data-order") or cells["symbol"].get_text()).strip().upper()
        try:
            out[sym] = {k: float(cells[k].get("data-order")) for k in ("ldcp", "open", "high", "low", "close", "volume")}
        except (TypeError, ValueError):
            continue  # row without numeric data (e.g. suspended symbol)
    return out


def parse_kse100(home_html: str) -> tuple[str | None, float | None, bool]:
    """(market date 'YYYY-MM-DD', close, session_final) from the homepage index panel; any part may be None.
    The panel carries data-date="2026-11-06 16:50:00" data-close="173886.68" for the last published index value."""
    m = re.search(r'data-name="KSE100"[^>]*?data-date="(\d{4}-\d{2}-\d{2}) (\d{2}):(\d{2})[^"]*"[^>]*?data-close="([\d.]+)"', home_html)
    if m:
        return m.group(1), float(m.group(4)), int(m.group(2)) * 60 + int(m.group(3)) >= MIN_FINAL_MINUTE
    m = re.search(r'topIndices__item__name">KSE100</div><div class="topIndices__item__val">([\d,]+(?:\.\d+)?)', home_html)
    return None, (float(m.group(1).replace(",", "")) if m else None), True


def fetch_kse100(html: str) -> float | None:
    """Kept for callers that only need the level."""
    return parse_kse100(html)[1]


def _rate(url_path: str) -> float:
    data = json.loads(get_with_retry(f"https://api.frankfurter.dev/v2/rate/{url_path}"))
    return float(data["rate"] if "rate" in data else next(iter(data["rates"].values())))


def fetch_fx() -> tuple[float, float]:
    """(USDPKR, gold PKR per ounce). Falls back to CurrencyFreaks for PKR if Frankfurter lacks it."""
    try:
        usdpkr = _rate("usd/pkr")
    except Exception:
        key = _ssm("/risklens/fx/api_key")
        data = json.loads(http_get(f"https://api.currencyfreaks.com/v2.0/rates/latest?apikey={key}&symbols=PKR"))
        usdpkr = float(data["rates"]["PKR"])
    usd_per_oz = 1.0 / _rate("usd/xau")
    return usdpkr, usd_per_oz * usdpkr


def _ssm(name: str) -> str:
    import boto3

    return boto3.client("ssm").get_parameter(Name=name, WithDecryption=True)["Parameter"]["Value"]


def build_rows(day: str, table: dict, kse: float | None, usdpkr: float | None, gold: float | None) -> list[str]:
    rows = []
    for t in STOCKS:
        r = table.get(t)
        if r:
            rows.append(f"{day},{t},{r['open']},{r['high']},{r['low']},{r['close']},{int(r['volume'])}")
    if kse:
        rows.append(f"{day},KSE100,{kse},{kse},{kse},{kse},0")
    if gold:
        rows.append(f"{day},GOLD,{gold:.2f},{gold:.2f},{gold:.2f},{gold:.2f},0")
    if usdpkr:
        rows.append(f"{day},USDPKR,{usdpkr},{usdpkr},{usdpkr},{usdpkr},0")
    rows.append(f"{day},TBILL,{TBILL_PRICE},{TBILL_PRICE},{TBILL_PRICE},{TBILL_PRICE},0")
    return rows


def is_holiday(today: dict, previous: dict | None) -> bool:
    """Same universe numbers as the last raw capture means the market did not trade."""
    if previous is None:
        return False
    keys = [t for t in STOCKS if t in today and t in previous]
    return bool(keys) and all(
        all(today[t][f] == previous[t][f] for f in ("close", "high", "low", "volume")) for t in keys)


def handler(event, context):
    """Event (all optional): {"date": "YYYY-MM-DD" to override the market date, "force": true to overwrite an existing day}."""
    import boto3
    from botocore.exceptions import ClientError

    s3 = boto3.client("s3")
    bucket = os.environ["DATA_BUCKET"]
    event = event or {}
    today = datetime.now(PKT).date().isoformat()

    home = get_with_retry(PSX + "/").decode("utf-8", "replace")
    market_date, kse, final = parse_kse100(home)
    day = event.get("date") or market_date or today
    if market_date == today and not final and not event.get("force"):
        return {"date": day, "status": "market_open", "rows": 0}  # session may still be running; retry after close
    key = f"prices/daily/{day}.csv"
    if not event.get("force"):
        try:
            s3.head_object(Bucket=bucket, Key=key)
            return {"date": day, "status": "already_loaded", "rows": 0}  # holiday/weekend: portal still shows the last session
        except ClientError as e:
            if e.response["Error"]["Code"] not in ("404", "NoSuchKey", "NotFound"):
                raise

    token = extract_req_id(home)
    html = get_with_retry(f"{PSX}/market-watch", {"X-Requested-With": "XMLHttpRequest", "Referer": PSX + "/",
                                                  "X-Req-Id": token}).decode("utf-8", "replace")
    s3.put_object(Bucket=bucket, Key=f"raw/{day}/market-watch.html", Body=html.encode(), ContentType="text/html")
    table = parse_market_watch(html)
    prev = None
    keys = [o["Key"] for o in s3.list_objects_v2(Bucket=bucket, Prefix="raw/").get("Contents", [])
            if o["Key"].endswith("market-watch.html") and f"raw/{day}/" not in o["Key"]]
    if keys:
        prev = parse_market_watch(s3.get_object(Bucket=bucket, Key=max(keys))["Body"].read().decode())
    if is_holiday(table, prev) and not event.get("force"):
        return {"date": day, "status": "holiday", "rows": 0}
    try:
        usdpkr, gold = fetch_fx()
    except Exception:
        usdpkr = gold = None  # ingest rule 2 tolerates up to 20% missing tickers
    rows = build_rows(day, table, kse, usdpkr, gold)
    body = HEADER + "\n" + "\n".join(rows) + "\n"
    s3.put_object(Bucket=bucket, Key=key, Body=body.encode(), ContentType="text/csv")
    return {"date": day, "status": "written", "rows": len(rows), "kse100": kse is not None, "fx": usdpkr is not None}
