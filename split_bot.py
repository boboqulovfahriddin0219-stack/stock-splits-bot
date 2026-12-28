import os
import datetime as dt
import requests

TG_TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
TG_CHAT_ID = os.environ["TELEGRAM_CHAT_ID"]
DAYS_AHEAD = int(os.environ.get("DAYS_AHEAD", "3"))
MAX_PENNY_PRICE = float(os.environ.get("MAX_PENNY_PRICE", "5.0"))

WATCHLIST = [
    "FFAI", "JEM", "SEGG", "DUO", "AIDX", "KTTA",
    "AAPL", "NVDA", "TSLA", "MSFT", "AMZN", "META", "GOOGL",
]

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
    "Accept": "application/json, text/plain, */*",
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
        num = float(parts[0])
        den = float(parts[1])
        return num, den
    except ValueError:
        return None, None


def get_yahoo_price(ticker: str):
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{ticker}?range=5d&interval=1d"
    try:
        r = requests.get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=15)
        r.raise_for_status()
        res = ((r.json().get("chart") or {}).get("result") or [])
        if not res:
            return None
        return (res[0].get("meta") or {}).get("regularMarketPrice")
    except Exception:
        return None


def get_nasdaq_splits(days_ahead: int):
    today = dt.date.today()
    items = []

    for i in range(days_ahead + 1):
        day = today + dt.timedelta(days=i)
        date_str = day.isoformat()
        url = f"https://api.nasdaq.com/api/calendar/splits?date={date_str}"
        try:
            r = requests.get(url, headers=HEADERS, timeout=20)
            r.raise_for_status()
            rows = (((r.json().get("data") or {}).get("rows")) or [])
            for row in rows:
                symbol = (row.get("symbol") or "").strip().upper()
                if not symbol:
                    continue
                ratio_raw = (row.get("ratio") or "?").strip()
                num, den = parse_ratio(ratio_raw)

                price = get_yahoo_price(symbol)
                est_after = None
                if isinstance(price, (int, float)) and num and den and num != 0:
                    est_after = float(price) / (num / den)

                is_penny = isinstance(price, (int, float)) and price <= MAX_PENNY_PRICE

                items.append({
                    "ticker": symbol,
                    "date": row.get("executionDate") or date_str,
                    "ratio": ratio_raw,
                    "price": price,
                    "est_after": est_after,
                    "is_penny": is_penny,
                    "in_watch": symbol in WATCHLIST,
                })
        except Exception as e:
            print(f"[NASDAQ XATO {date_str}]: {e}")

    return items


def format_msg(items, days_ahead: int):
    if not items:
        return (
            f"Bugun va yaqin {days_ahead} kunda split topilmadi.\n"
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
    url = f"https://api.telegram.org/bot{TG_TOKEN}/sendMessage"
    r = requests.post(
        url,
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
    print(f"Start: {dt.date.today()}, DAYS_AHEAD={DAYS_AHEAD}, MAX_PENNY={MAX_PENNY_PRICE}")
    items = get_nasdaq_splits(DAYS_AHEAD)
    print(f"Found splits: {len(items)}")
    msg = format_msg(items, DAYS_AHEAD)
    send_tg(msg)


if __name__ == "__main__":
    main()
