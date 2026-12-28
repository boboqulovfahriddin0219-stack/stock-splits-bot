import os
import datetime as dt
import requests

TG_TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
TG_CHAT_ID = os.environ["TELEGRAM_CHAT_ID"]

WATCHLIST = [
    "AAPL", "NVDA", "TSLA", "MSFT", "AMZN", "META", "GOOGL",
    "FFAI", "JEM", "SEGG", "DUO", "AIDX", "KTTA",
]
DAYS_AHEAD = int(os.environ.get("DAYS_AHEAD", "14"))

HEADERS = {"User-Agent": "Mozilla/5.0"}


def get_yahoo_split_and_price(ticker: str):
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{ticker}?range=3mo&interval=1d&events=splits"
    r = requests.get(url, headers=HEADERS, timeout=20)
    r.raise_for_status()
    data = r.json()

    result = (data.get("chart") or {}).get("result") or []
    if not result:
        return None, []

    res = result[0]
    meta = res.get("meta") or {}
    price = meta.get("regularMarketPrice")

    splits_raw = ((res.get("events") or {}).get("splits")) or {}
    splits = []
    today = dt.date.today()
    limit_date = today + dt.timedelta(days=DAYS_AHEAD)

    for _, item in splits_raw.items():
        ts = item.get("date")
        if not ts:
            continue
        split_date = dt.datetime.fromtimestamp(ts, tz=dt.timezone.utc).date()
        if (today - dt.timedelta(days=3)) <= split_date <= limit_date:
            num = item.get("numerator")
            den = item.get("denominator")
            ratio_str = f"{num}:{den}" if num and den else item.get("splitRatio", "?")
            est_price = None
            if price and num and den and float(num) != 0:
                est_price = float(price) / (float(num) / float(den))
            splits.append({
                "ticker": ticker,
                "date": split_date.isoformat(),
                "ratio": ratio_str,
                "price": price,
                "est_price": est_price,
            })

    return price, splits


def format_msg(items):
    if not items:
        return f"Bugun va yaqin {DAYS_AHEAD} kunda tanlangan ro'yxatda split topilmadi."

    lines = ["📊 <b>Aksiyalar spliti (bepul manba)</b>\n"]
    for it in items:
        price_str = f"${it['price']:.2f}" if isinstance(it["price"], (int, float)) else "noma'lum"
        est_str = f"${it['est_price']:.2f}" if isinstance(it["est_price"], (int, float)) else "noma'lum"
        lines.append(
            f"• <b>{it['ticker']}</b>\n"
            f"  Sana: <code>{it['date']}</code>\n"
            f"  Nisbat: <b>{it['ratio']}</b>\n"
            f"  Hozirgi narx: <b>{price_str}</b>\n"
            f"  Splitdan keyin (taxminiy): <b>{est_str}</b>"
        )
    return "\n\n".join(lines)


def send_tg(text: str):
    url = f"https://api.telegram.org/bot{TG_TOKEN}/sendMessage"
    r = requests.post(
        url,
        json={"chat_id": TG_CHAT_ID, "text": text, "parse_mode": "HTML"},
        timeout=20,
    )
    r.raise_for_status()


def main():
    all_splits = []
    for ticker in WATCHLIST:
        try:
            _, splits = get_yahoo_split_and_price(ticker)
            all_splits.extend(splits)
        except Exception as e:
            all_splits.append({
                "ticker": ticker,
                "date": "-",
                "ratio": f"xato: {e}",
                "price": None,
                "est_price": None,
            })
    send_tg(format_msg(all_splits))


if __name__ == "__main__":
    main()
