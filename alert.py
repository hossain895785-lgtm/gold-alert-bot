import io
import json
import os
import urllib.parse
import urllib.request
from datetime import datetime, timezone, timedelta

BOT_TOKEN = os.environ.get("BOT_TOKEN", "").strip()
CHAT_ID = os.environ.get("CHAT_ID", "").strip()

STATE_FILE = "state.json"
LIVE_CHART_URL = "https://hossain895785-lgtm.github.io/gold-alert-bot/"
VORI_GRAMS = 11.664
TROY_OUNCE_GRAMS = 31.1035


def fetch_json(url):
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "Mozilla/5.0"}
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8"))


def build_live_chart_image(prev_price, curr_price, time_str):
    chart_config = {
        "type": "line",
        "data": {
            "labels": ["Previous", "Current"],
            "datasets": [{
                "label": "XAU/USD ($)",
                "data": [round(prev_price, 2), round(curr_price, 2)],
                "borderColor": "#22c55e",
                "backgroundColor": "rgba(34, 197, 94, 0.2)",
                "pointBackgroundColor": "#ffffff",
                "pointRadius": 6,
                "fill": True,
                "tension": 0.25
            }]
        },
        "options": {
            "plugins": {
                "title": {
                    "display": True,
                    "text": f"XAU/USD Live Chart ({time_str})",
                    "color": "#f8fafc"
                },
                "legend": {"labels": {"color": "#e2e8f0"}}
            },
            "scales": {
                "x": {"ticks": {"color": "#cbd5e1"}},
                "y": {"ticks": {"color": "#cbd5e1"}}
            }
        }
    }

    encoded = urllib.parse.quote(json.dumps(chart_config), safe="")
    chart_url = f"https://quickchart.io/chart?w=800&h=450&bkg=%230f172a&c={encoded}"
    req = urllib.request.Request(chart_url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=25) as resp:
        return resp.read()


def send_telegram_photo_with_caption(photo_bytes, caption):
    if not BOT_TOKEN or not CHAT_ID:
        print("BOT_TOKEN or CHAT_ID missing.")
        return False

    boundary = "----GoldAlertBoundary7MA4YWxkTrZu0gW"
    body = io.BytesIO()

    def add_field(name, value):
        body.write(f"--{boundary}\r\n".encode("utf-8"))
        body.write(f'Content-Disposition: form-data; name="{name}"\r\n\r\n'.encode("utf-8"))
        body.write(f"{value}\r\n".encode("utf-8"))

    add_field("chat_id", CHAT_ID)
    add_field("caption", caption)
    add_field("parse_mode", "Markdown")

    body.write(f"--{boundary}\r\n".encode("utf-8"))
    body.write(b'Content-Disposition: form-data; name="photo"; filename="live_gold_chart.png"\r\n')
    body.write(b"Content-Type: image/png\r\n\r\n")
    body.write(photo_bytes)
    body.write(b"\r\n")
    body.write(f"--{boundary}--\r\n".encode("utf-8"))

    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendPhoto"
    req = urllib.request.Request(
        url,
        data=body.getvalue(),
        headers={"Content-Type": f"multipart/form-data; boundary={boundary}"},
        method="POST"
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        res = json.loads(resp.read().decode("utf-8"))
        return bool(res.get("ok"))


def get_gold_data():
    try:
        gold_json = fetch_json("https://api.gold-api.com/price/XAU")
        usd_per_ounce = float(gold_json.get("price", 0))
        if usd_per_ounce <= 0:
            return None

        fx_json = fetch_json("https://open.er-api.com/v6/latest/USD")
        usd_to_bdt = float(fx_json.get("rates", {}).get("BDT", 120))

        usd_per_gram = usd_per_ounce / TROY_OUNCE_GRAMS
        usd_per_vori = usd_per_gram * VORI_GRAMS

        bdt_per_gram = round(usd_per_gram * usd_to_bdt)
        bdt_per_vori = round(usd_per_vori * usd_to_bdt)

        return {
            "usd_per_ounce": round(usd_per_ounce, 2),
            "usd_to_bdt": round(usd_to_bdt, 2),
            "usd_per_gram": round(usd_per_gram, 2),
            "usd_per_vori": round(usd_per_vori, 2),
            "bdt_per_gram": bdt_per_gram,
            "bdt_per_vori": bdt_per_vori,
        }
    except Exception as e:
        print("Error fetching gold price:", e)
        return None


def load_state():
    if os.path.exists(STATE_FILE):
        try:
            with open(STATE_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                return data.get("last_price_usd")
        except Exception:
            pass
    return None


def save_state(data_dict, time_str):
    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump({
            "last_price_usd": data_dict["usd_per_ounce"],
            "last_bdt_per_vori": data_dict["bdt_per_vori"],
            "last_bdt_per_gram": data_dict["bdt_per_gram"],
            "updated_at": time_str
        }, f, ensure_ascii=False, indent=2)


def dhaka_time():
    bd_tz = timezone(timedelta(hours=6))
    return datetime.now(bd_tz).strftime("%d/%m/%Y %I:%M %p")


def main():
    gold = get_gold_data()
    if not gold:
        return

    usd_per_ounce = gold["usd_per_ounce"]
    now_str = dhaka_time()
    last_price = load_state()

    if last_price is None:
        save_state(gold, now_str)
        print(f"Initial price saved: ${usd_per_ounce}")
        return

    last_price = float(last_price)

    # শুধু দাম আগের চেয়ে বাড়লেই মেসেজ ও চার্টের ছবি পাঠাবে
    if usd_per_ounce > last_price:
        diff_usd = round(usd_per_ounce - last_price, 2)
        diff_vori_bdt = round(diff_usd / TROY_OUNCE_GRAMS * VORI_GRAMS * gold["usd_to_bdt"])

        caption = (
            f"📈 *GOLD PRICE INCREASED!*\n\n"
            f"🔺 বৃদ্ধি: *+${diff_usd:.2f}* (~*+৳{diff_vori_bdt:,}*/ভরি)\n"
            f"🔹 আগে ছিল: *${last_price:.2f}* / আউন্স\n"
            f"💰 এখন স্পট গোল্ড: *${usd_per_ounce:.2f}* / আউন্স\n"
            f"💵 রেট: *1 USD = ৳{gold['usd_to_bdt']}*\n\n"
            f"⚖️ *ভরি ও গ্রাম একসাথে (২৪K সমতুল্য):*\n"
            f"├ *প্রতি ভরি:* *৳{gold['bdt_per_vori']:,}* (*${gold['usd_per_vori']:.2f}*)\n"
            f"└ *প্রতি গ্রাম:* *৳{gold['bdt_per_gram']:,}* (*${gold['usd_per_gram']:.2f}*)\n\n"
            f"📊 লাইভ চার্ট পেজ: [এখানে দেখুন]({LIVE_CHART_URL})\n"
            f"⏰ সময়: {now_str}"
        )
        photo_bytes = build_live_chart_image(last_price, usd_per_ounce, now_str)
        if send_telegram_photo_with_caption(photo_bytes, caption):
            save_state(gold, now_str)

    else:
        save_state(gold, now_str)
        print("Price not increased. No message sent.")


if __name__ == "__main__":
    main()
