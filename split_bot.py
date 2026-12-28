import os
import datetime as dt
import requests

TG_TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
TG_CHAT_ID = os.environ["TELEGRAM_CHAT_ID"]
DAYS_AHEAD = int(os.environ.get("DAYS_AHEAD", "30"))
MAX_PENNY_PRICE = float(os.environ.get("MAX_PENNY_PRICE", "5.0"))

WATCHLIST = [
    "FFAI", "JEM", "SEGG", "DUO", "AIDX", "KTTA",
    "AAPL", "NVDA", "TSLA", "MSFT", "AMZN", "META", "GOOGL",
]

SITE_CHECKS = [
    ("Finranks", "https://finranks.com/"),
    ("Finviz", "https://finviz.com/"),
    ("Tradytics Options", "https://tradytics.com/options"),
]

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
}


def check_sites():
    statuses = []
    for name, url in SITE_CHECKS:
        try:
            r = requests.get(url, headers=HEADERS, timeout=12, allow_redirects=True)
            if r.status_code == 200:
                state = "ochiq (200)"
            elif r.status_code in (401, 403, 429):
                state = f"blok/cheklov ({r.status_code})"
            else:
                state = f"holat {r.status_code}"
        except Exception as e:
            state = f"ulana olmadi ({type(e).__name__})"
        statuses.append(f'• <a href="{url}">{name}</a>: <b>{state}</b>')
    return statuses


def get_yahoo_splits(ticker: str, days_ahead: int):
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{ticker}?range=6mo&interval=1d&events=splits"
    r = requests.get(url, headers=HEADERS, timeout=20)
    r.raise_for_status()
    res = ((r.json().get("chart") or {}).get("result") or [])
    if not res:
        return None, []

    meta = res[0].get("meta") or {}
    price = meta.get("regularMarketPrice")
    splits_raw = ((res[0].get("events") or {}).get("splits")) or {}

    today = dt.date.today()
    limit_date = today + dt.timedelta(days=days_ahead)
    found = []

    for _, item in splits_raw.items():
        ts = item.get("date")
        if not ts:
            continue
        sdate = dt.datetime.fromtimestamp(ts, tz=dt.timezone.utc).date()
        if (today - dt.timedelta(days=14)) <= sdate <= limit_date:
            num = item.get("numerator")
            den = item.get("denominator")
            ratio_str = f"{num}:{den}" if num and den else item.get("splitRatio", "?")
            est_after = (
                float(price) / (float(num) / float(den))
                if isinstance(price, (int, float)) and num and den and float(num) != 0
                else None
            )
            found.append({
                "ticker": ticker,
                "date": sdate.isoformat(),
                "ratio": ratio_str,
                "price": price,
                "est_after": est_after,
                "is_penny": isinstance(price, (int, float)) and price <= MAX_PENNY_PRICE,
            })
    return price, found


def main():
    site_lines = check_sites()
    all_splits = []
    snapshots = []

    for sym in WATCHLIST:
        try:
            price, splits = get_yahoo_splits(sym, DAYS_AHEAD)
            snapshots.append((sym, price))
            all_splits.extend(splits)
        except Exception as e:
            print(f"[YAHOO XATO] {sym}: {e}")

    lines = [f"<b>Aksiyalar va saytlar holati ({DAYS_AHEAD} kun)</b>\n"]

    lines.append("<b>Saytlar holati:</b>")
    lines.extend(site_lines)

    lines.append("\n<b>Splitlar:</b>")
    if all_splits:
        for it in all_splits:
            p = f"${it['price']:.2f}" if isinstance(it["price"], (int, float)) else "noma'lum"
            a = f"${it['est_after']:.2f}" if isinstance(it["est_after"], (int, float)) else "noma'lum"
            penny = " [PENNY]" if it["is_penny"] else ""
            lines.append(
                f"• <b>{it['ticker']}</b>{penny} — <code>{it['date']}</code> — <b>{it['ratio']}</b> ({p} → {a})"
            )
    else:
        lines.append("Yaqin oraliqda split topilmadi.")

    lines.append("\n<b>Kuzatuv narxlari:</b>")
    for sym, price in snapshots:
        p = f"${price:.2f}" if isinstance(price, (int, float)) else "noma'lum"
        tag = " [PENNY]" if isinstance(price, (int, float)) and price <= MAX_PENNY_PRICE else ""
        lines.append(f"• <b>{sym}</b>{tag}: <b>{p}</b>")

    text = "\n".join(lines)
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


if __name__ == "__main__":
    main()
