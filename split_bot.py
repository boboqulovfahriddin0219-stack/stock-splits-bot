import os
import datetime as dt
import requests

BOT_TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
CHAT_ID = os.environ["TELEGRAM_CHAT_ID"]
FINNHUB_KEY = os.environ.get("FINNHUB_API_KEY", "").strip()
DAYS_AHEAD = int(os.environ.get("DAYS_AHEAD", "3"))

def get_splits(days_ahead=3):
    today = dt.date.today()
    end = today + dt.timedelta(days=days_ahead)
    r = requests.get(
        "https://finnhub.io/api/v1/stock/split",
        params={"from": today.isoformat(), "to": end.isoformat(), "token": FINNHUB_KEY},
        timeout=20,
    )
    r.raise_for_status()
    data = r.json()
    return data if isinstance(data, list) else []

def format_msg(splits):
    if not splits:
        return "📉 Bugun/yaqin kunlarda stock split topilmadi."
    rev, fwd = [], []
    for s in splits:
        sym = s.get("symbol", "?")
        d = s.get("date", "?")
        num, den = s.get("numerator", 0), s.get("denominator", 0)
        row = f"• <b>{sym}</b> — <code>{d}</code> | {num}:{den}"
        if num and den and float(num) < float(den):
            rev.append(row)
        else:
            fwd.append(row)
    parts = ["📊 <b>Stock Splits</b>"]
    if rev:
        parts.append("⚠️ <b>Reverse:</b>\n" + "\n".join(rev[:30]))
    if fwd:
        parts.append("📈 <b>Forward:</b>\n" + "\n".join(fwd[:30]))
    return "\n\n".join(parts)[:3900]

def send_tg(text):
    r = requests.post(
        f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage",
        json={"chat_id": CHAT_ID, "text": text, "parse_mode": "HTML", "disable_web_page_preview": True},
        timeout=20,
    )
    r.raise_for_status()

if __name__ == "__main__":
    send_tg(format_msg(get_splits(DAYS_AHEAD)))
