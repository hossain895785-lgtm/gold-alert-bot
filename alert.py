import json
import os
import urllib.request
from datetime import datetime, timezone, timedelta

BOT_TOKEN = os.environ.get("BOT_TOKEN", "").strip()
CHAT_ID = os.environ.get("CHAT_ID", "").strip()

STATE_FILE = "state.json"
LIVE_CHART_URL = "https://hossain895785-lgtm.github.io/gold-alert-bot/"


def fetch_json(url):
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "Mozilla/5.0"}
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8"))


def get_gold_data():
    try:
        gold_json = fetch_json("https://api.gold-api.com/price/XAU")
        usd_per_ounce = float(gold_json.get("price", 0))
        if usd_per_ounce <= 0:
            return None

        fx_json = fetch_json("https://open.er-api.com/v6/latest/USD")
        usd_to_bdt = float(fx_json.get("rates", {}).get("BDT", 120))

        usd_per_gram = usd_per_ounce / 31.1035
        bdt_per_vori = round(usd_per_gram * 11.664 * usd_to_bdt)

        return round(usd_per_ounce, 2), bdt_per_vori, round(usd_to_bdt, 2)
    except Exception as e:
        print("Error fetching gold price:", e)
        return None


def send_telegram_message(text):
    if not BOT_TOKEN or not CHAT_ID:
        print("BOT_TOKEN or CHAT_ID missing.")
        return False

    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
    data = json.dumps({
        "chat_id": CHAT_ID,
        "text": text,
        "parse_mode": "Markdown"
    }).encode("utf-8")

    req = urllib.request.Request(
        url,
        data=data,
        headers={"Content-Type": "application/json"}
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        res = json.loads(resp.read().decode("utf-8"))
        return bool(res.get("ok"))


def load_state():
    if os.path.exists(STATE_FILE):
        try:
            with open(STATE_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                return data.get("last_price_usd")
        except Exception:
            pass
    return None


def save_state(price_usd, bdt_per_vori):
    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump({
            "last_price_usd": price_usd,
            "last_bdt_per_vori": bdt_per_vori,
            "updated_at": dhaka_time()
        }, f, ensure_ascii=False, indent=2)


def dhaka_time():
    bd_tz = timezone(timedelta(hours=6))
    return datetime.now(bd_tz).strftime("%d/%m/%Y %I:%M %p")


def main():
    gold_data = get_gold_data()
    if not gold_data:
        return

    usd_per_ounce, bdt_per_vori, usd_to_bdt = gold_data
    last_price = load_state()

    # প্রথমবার রান করলে বর্তমান দাম সেভ করে রাখবে
    if last_price is None:
        save_state(usd_per_ounce, bdt_per_vori)
        print(f"Initial price saved: ${usd_per_ounce}")
        return

    last_price = float(last_price)

    if usd_per_ounce > last_price:
        diff = round(usd_per_ounce - last_price, 2)
        msg = (
            f"📈 *GOLD PRICE INCREASED!*\n\n"
            f"🔺 বৃদ্ধি: *+${diff:.2f}* (আগে ছিল: *${last_price:.2f}*)\n"
            f"💰 বর্তমান স্পট গোল্ড: *${usd_per_ounce:.2f}* / আউন্স\n"
            f"🇧🇩 আনুমানিক ভরি: *৳{bdt_per_vori:,}* (২৪K • 1 USD = ৳{usd_to_bdt})\n"
            f"📊 লাইভ মার্কেট চার্ট: [এখানে দেখুন]({LIVE_CHART_URL})\n"
            f"⏰ সময়: {dhaka_time()}"
        )
        if send_telegram_message(msg):
            save_state(usd_per_ounce, bdt_per_vori)

    elif usd_per_ounce < last_price:
        diff = round(last_price - usd_per_ounce, 2)
        msg = (
            f"📉 *GOLD PRICE DECREASED!*\n\n"
            f"🔻 হ্রাস: *-${diff:.2f}* (আগে ছিল: *${last_price:.2f}*)\n"
            f"💰 বর্তমান স্পট গোল্ড: *${usd_per_ounce:.2f}* / আউন্স\n"
            f"🇧🇩 আনুমানিক ভরি: *৳{bdt_per_vori:,}* (২৪K • 1 USD = ৳{usd_to_bdt})\n"
            f"📊 লাইভ মার্কেট চার্ট: [এখানে দেখুন]({LIVE_CHART_URL})\n"
            f"⏰ সময়: {dhaka_time()}"
        )
        if send_telegram_message(msg):
            save_state(usd_per_ounce, bdt_per_vori)

    else:
        print("Price unchanged. No message sent.")


if __name__ == "__main__":
    main()
