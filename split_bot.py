import os
import datetime as dt
import requests

TG_TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
TG_CHAT_ID = os.environ["TELEGRAM_CHAT_ID"]
DAYS_AHEAD = int(os.environ.get("DAYS_AHEAD", "7"))
MAX_PENNY_PRICE = float(os.environ.get("MAX_PENNY_PRICE", "5.0"))

WATCHLIST = [
    "FFAI", "JEM", "SEGG", "DUO", "AIDX", "KTTA",
    "AAPL", "NVDA", "TSLA", "MSFT", "AMZN", "META", "GOOGL",
]

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "en-US,en;q=0.9",
    "Origin": "https://www.nasdaq.com",
    "Referer": "https://www.nasdaq.com/",
}

RESOURCE_LINKS = (
    '<a href="https://finranks.com/">Finranks</a> · '
    '<a href="https://finviz.com/">Finviz</a> · '
    '<a href="https://tradytics.com/options">Tradytics Options</a>'
)


def parse_ratio(ratio_text: str):
    if not ratio_text or ":" not in ratio_text:
        return None, None
    parts = ratio_text.replace(" ", "").split(":")
    if len(parts) != 2:
        return None, None
    try:
        return float(parts[0]), float(parts[1])
    except ValueError:
        return None, None


def get_yahoo_chart(ticker: str):
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{ticker}?range=3mo&interval=1d&events=splits"
    r = requests.get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=20)
    r.raise_for_status()
    res = ((r.json().get("chart") or {}).get("result") or [])
    if not res:
        return None, []
    meta = res[0].get("meta") or {}
    price = meta.get("regularMarketPrice")
    splits_raw = ((res[0].get("events") or {}).get("splits")) or {}
    return price, list(splits_raw.values())


def get_nasdaq_splits(days_ahead: int):
    today = dt.date.today()
    items = []
    errors = []

    for i in range(days_ahead + 1):
        day = today + dt.timedelta(days=i)
        date_str = day.isoformat()
        url = f"https://api.nasdaq.com/api/calendar/splits?date={date_str}"
        try:
            r = requests.get(url, headers=HEADERS, timeout=20)
            r.raise_for_status()
            rows = (((r.json().get("data") or {}).get("rows")) or [])
            print(f"NASDAQ {date_str}: {len(rows)} ta qator")
            for row in rows:
                symbol = (row.get("symbol") or "").strip().upper()
                if not symbol:
                    continue
                ratio_raw = (row.get("ratio") or "?").strip()
                num, den = parse_ratio(ratio_raw)
                price = None
                try:
                    price, _ = get_yahoo_chart(symbol)
                except Exception:
                    pass
                est_after = (
                    float(price) / (num / den)
                    if isinstance(price, (int, float)) and num and den and num != 0
                    else None
                )
                items.append({
                    "ticker": symbol,
                    "date": row.get("executionDate") or date_str,
                    "ratio": ratio_raw,
                    "price": price,
                    "est_after": est_after,
                    "is_penny": isinstance(price, (int, float)) and price <= MAX_PENNY_PRICE,
                    "in_watch": symbol in WATCHLIST,
                })
        except Exception as e:
            err = f"{date_str}: {e}"
            errors.append(err)
            print(f"[NASDAQ XATO] {err}")

    return items, errors


def get_yahoo_watchlist_splits(days_ahead: int):
    today = dt.date.today()
    limit_date = today + dt.timedelta(days=days_ahead)
    found = []
    for sym in WATCHLIST:
        try:
            price, splits = get_yahoo_chart(sym)
            for item in splits:
                ts = item.get("date")
                if not ts:
                    continue
                sdate = dt.datetime.fromtimestamp(ts, tz=dt.timezone.utc).date()
                if (today - dt.timedelta(days=3)) <= sdate <= limit_date:
                    num = item.get("numerator")
                    den = item.get("denominator")
                    ratio_str = f"{num}:{den}" if num and den else item.get("splitRatio", "?")
                    est_after = (
                        float(price) / (float(num) / float(den))
                        if isinstance(price, (int, float)) and num and den and float(num) != 0
                        else None
                    )
                    found.append({
                        "ticker": sym,
                        "date": sdate.isoformat(),
                        "ratio": ratio_str,
                        "price": price,
                        "est_after": est_after,
                        "is_penny": isinstance(price, (int, float)) and price <= MAX_PENNY_PRICE,
                        "in_watch": True,
                    })
        except Exception as e:
            print(f"[YAHOO XATO] {sym}: {e}")
    print(f"YAHOO topilganlar: {len(found)}")
    return found


def format_msg(items, errors, days_ahead: int):
    if not items:
        err_note = f"\n<i>Manba xatosi: {errors[0]}</i>" if errors else ""
        return (
            f"Bugun va yaqin {days_ahead} kunda split topilmadi.{err_note}\n"
            f"{RESOURCE_LINKS}"
        )

    penny_items = [x for x in items if x["is_penny"]]
    selected = penny_items if penny_items else [x for x in items if x["in_watch"]] or items[:10]
    heading = (
        f"Penny splitlar (≤ ${MAX_PENNY_PRICE:.0f}, {days_ahead} kun)"
        if penny_items
        else f"Splitlar ({days_ahead} kun)"
    )

    lines = [f"<b>{heading}</b>\n"]
    for it in selected[:12]:
        price_str = f"${it['price']:.2f}" if isinstance(it["price"], (int, float)) else "noma'lum"
        after_str = f"${it['est_after']:.2f}" if isinstance(it["est_after"], (int, float)) else "noma'lum"
        tag = " [PENNY]" if it["is_penny"] else ""
        lines.append(
            f"• <b>{it['ticker']}</b>{tag}\n"
            f"  Sana: <code>{it['date']}</code>\n"
            f"  Split: <b>{it['ratio']}</b>\n"
            f"  Hozirgi narx: <b>{price_str}</b> → Keyin: <b>{after_str}</b>"
        )

    lines.append(f"\nManbalar: {RESOURCE_LINKS}")
    return "\n".join(lines)


def send_tg(text: str):
    r = requests.post(
        f"https://api.telegram.org/bot{TG_TOKEN}/sendMessage",
        json={
            "chat_id": TG_CHAT_ID,
            "text": text,
            "parse_mode": "HTML",
            "disable_web_page_preview": True,
        },
        timeout=20,
    )
    r.raise_for_status()
    print("Telegram OK:", r.status_code)


def main():
    nasdaq_items, errors = get_nasdaq_splits(DAYS_AHEAD)
    yahoo_items = get_yahoo_watchlist_splits(DAYS_AHEAD)

    merged = {}
    for it in nasdaq_items + yahoo_items:
        merged[(it["ticker"], it["date"])] = it

    items = list(merged.values())
    print(f"Jami noyob splitlar: {len(items)}")
    send_tg(format_msg(items, errors, DAYS_AHEAD))


if __name__ == "__main__":
    main()
