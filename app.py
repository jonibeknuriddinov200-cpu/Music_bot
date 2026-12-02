import html
import logging
import os
from urllib.parse import quote

import requests
from flask import Flask, jsonify, request
from upstash_redis import Redis

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("trendmusicuz")

app = Flask(__name__)

BOT_TOKEN = os.environ["BOT_TOKEN"]
WEBHOOK_SECRET = os.environ["WEBHOOK_SECRET"]
WEBHOOK_URL = os.environ["WEBHOOK_URL"].rstrip("/")
APPLE_COUNTRY = os.getenv("APPLE_COUNTRY", "us").lower()

TELEGRAM_API = f"https://api.telegram.org/bot{BOT_TOKEN}"
redis = Redis.from_env()


def tg(method, payload):
    response = requests.post(
        f"{TELEGRAM_API}/{method}", json=payload, timeout=25
    )
    response.raise_for_status()
    result = response.json()
    if not result.get("ok"):
        raise RuntimeError(f"Telegram API error: {result}")
    return result.get("result")


def send_text(chat_id, text, keyboard=None):
    payload = {"chat_id": chat_id, "text": text, "parse_mode": "HTML"}
    if keyboard:
        payload["reply_markup"] = {"inline_keyboard": keyboard}
    return tg("sendMessage", payload)


def menu(chat_id):
    tg("sendMessage", {
        "chat_id": chat_id,
        "text": "🎧 <b>TrendMusicUZ</b> — xush kelibsiz!\n\n"
                "Har kuni trenddagi qo‘shiqlarni oling yoki musiqa qidiring.",
        "parse_mode": "HTML",
        "reply_markup": {
            "keyboard": [
                [{"text": "🔥 Bugungi TOP 10"}],
                [{"text": "🔎 Musiqa qidirish"}],
                [{"text": "🔔 Kunlik obuna"}, {"text": "🔕 Obunani bekor qilish"}],
                [{"text": "ℹ️ Bot haqida"}],
            ],
            "resize_keyboard": True,
        },
    })


def get_chart(limit=10):
    url = (
        f"https://rss.applemarketingtools.com/api/v2/"
        f"{APPLE_COUNTRY}/music/most-played/{limit}/songs.json"
    )
    response = requests.get(url, timeout=20)
    response.raise_for_status()
    return response.json()["feed"]["results"]


def chart_text(songs, title="🔥 BUGUNGI TOP 10 TREND"):
    lines = [f"<b>{html.escape(title)}</b>\n"]
    buttons = []
    for number, song in enumerate(songs[:10], 1):
        name = html.escape(song.get("name", "Noma'lum"))
        artist = html.escape(song.get("artistName", "Noma'lum"))
        query = quote(f"{song.get('name', '')} {song.get('artistName', '')}")
        youtube = f"https://www.youtube.com/results?search_query={query}"
        lines.append(
            f"<b>{number}. {name}</b>\n"
            f"🎤 {artist}\n"
            f'▶ <a href="{youtube}">YouTube’da tinglash</a>\n'
        )
        apple_url = song.get("url")
        row = [{"text": f"▶ {number}. YouTube", "url": youtube}]
        if apple_url:
            row.append({"text": "Apple Music", "url": apple_url})
        buttons.append(row)
    return "\n".join(lines), buttons


def send_chart(chat_id):
    try:
        songs = get_chart(10)
        text, keyboard = chart_text(songs)
        send_text(chat_id, text, keyboard)
    except Exception:
        log.exception("Chartni olish/yuborishda xato")
        send_text(chat_id, "Kechirasiz, hozir TOP 10 ro‘yxatini olish imkoni bo‘lmadi. Keyinroq urinib ko‘ring.")


def search_songs(chat_id, query):
    try:
        response = requests.get(
            "https://itunes.apple.com/search",
            params={"term": query, "entity": "song", "limit": 10, "country": APPLE_COUNTRY},
            timeout=20,
        )
        response.raise_for_status()
        results = response.json().get("results", [])
        if not results:
            send_text(chat_id, "😔 Hech narsa topilmadi. Boshqa nom bilan qidirib ko‘ring.")
            return

        lines = ["🔎 <b>Qidiruv natijalari</b>\n"]
        keyboard = []
        for index, song in enumerate(results[:10], 1):
            name = html.escape(song.get("trackName", "Noma'lum"))
            artist = html.escape(song.get("artistName", "Noma'lum"))
            query_url = quote(f"{song.get('trackName', '')} {song.get('artistName', '')}")
            youtube = f"https://www.youtube.com/results?search_query={query_url}"
            lines.append(f"<b>{index}. {name}</b>\n🎤 {artist}\n")
            row = [{"text": f"▶ {index}. YouTube", "url": youtube}]
            apple = song.get("trackViewUrl")
            if apple:
                row.append({"text": "Apple Music", "url": apple})
            keyboard.append(row)

        send_text(chat_id, "\n".join(lines), keyboard)
    except Exception:
        log.exception("Musiqa qidirishda xato")
        send_text(chat_id, "Qidiruvda xatolik yuz berdi. Birozdan keyin qayta urinib ko‘ring.")


def handle_message(message):
    chat = message.get("chat", {})
    chat_id = chat.get("id")
    text = (message.get("text") or "").strip()
    if not chat_id or not text:
        return

    if text.startswith("/start"):
        # /start qilgan foydalanuvchini kunlik yuborish ro'yxatiga qo'shamiz
        redis.sadd("tm:subscribers", str(chat_id))
        menu(chat_id)
        send_text(chat_id, "✅ Siz kunlik TOP 10 xabarlariga obuna bo‘ldingiz.\nObunani /stop bilan bekor qilishingiz mumkin.")
    elif text.startswith("/stop") or text == "🔕 Obunani bekor qilish":
        redis.srem("tm:subscribers", str(chat_id))
        send_text(chat_id, "🔕 Kunlik xabarlar obunasi bekor qilindi. Istasangiz /start bilan qayta obuna bo‘ling.")
    elif text.startswith("/today") or text == "🔥 Bugungi TOP 10":
        send_chart(chat_id)
    elif text.startswith("/search"):
        query = text[len("/search"):].strip()
        if query:
            search_songs(chat_id, query)
        else:
            send_text(chat_id, "Qidirish uchun nom yozing. Masalan: <code>/search Munisa Rizayeva</code>")
    elif text == "🔎 Musiqa qidirish":
        send_text(chat_id, "🔎 Qo‘shiq yoki ijrochi nomini yozing. Masalan: <code>/search The Weeknd</code>")
    elif text == "🔔 Kunlik obuna":
        redis.sadd("tm:subscribers", str(chat_id))
        send_text(chat_id, "🔔 Siz kunlik TOP 10 xabarlariga obuna bo‘ldingiz.")
    elif text == "ℹ️ Bot haqida":
        send_text(chat_id, "🎧 <b>TrendMusicUZ</b>\nApple Music chartlari asosida trend qo‘shiqlarni ko‘rsatadi.\n\n/start — menyu\n/today — TOP 10\n/search nom — musiqa qidirish\n/stop — kunlik obunani bekor qilish")
    elif text.startswith("/"):
        send_text(chat_id, "Buyruq topilmadi. Menyuni ochish uchun /start ni bosing.")
    else:
        search_songs(chat_id, text)


@app.get("/")
def home():
    return "TrendMusicUZ ishlayapti 🎵", 200


@app.get("/health")
def health():
    try:
        redis.ping()
        return jsonify(status="ok", redis="connected"), 200
    except Exception as exc:
        log.exception("Redis health check xatosi")
        return jsonify(status="error", redis=str(exc)), 503


@app.post("/webhook")
def webhook():
    supplied_secret = request.headers.get("X-Telegram-Bot-Api-Secret-Token", "")
    if supplied_secret != WEBHOOK_SECRET:
        return "Forbidden", 403

    update = request.get_json(silent=True) or {}
    try:
        if "message" in update:
            handle_message(update["message"])
    except Exception:
        log.exception("Update ishlashida xato")
    return "OK", 200


def register_webhook():
    result = tg("setWebhook", {
        "url": f"{WEBHOOK_URL}/webhook",
        "secret_token": WEBHOOK_SECRET,
        "allowed_updates": ["message"],
        "drop_pending_updates": True,
    })
    log.info("Webhook o'rnatildi: %s", result)


# Render serveri ishga tushganda Telegram webhook manzilini ro'yxatdan o'tkazadi.
try:
    register_webhook()
except Exception:
    log.exception("Webhook o'rnatilmadi. Environment Variables ni tekshiring.")
