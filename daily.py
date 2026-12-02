"""Render Cron Job har kuni shu faylni ishga tushiradi."""
import html
import logging
import os
from datetime import datetime, timezone
from urllib.parse import quote

import requests
from upstash_redis import Redis

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("trendmusicuz-daily")

BOT_TOKEN = os.environ["BOT_TOKEN"]
APPLE_COUNTRY = os.getenv("APPLE_COUNTRY", "us").lower()
redis = Redis.from_env()
TELEGRAM_API = f"https://api.telegram.org/bot{BOT_TOKEN}"


def get_chart():
    url = (
        f"https://rss.applemarketingtools.com/api/v2/"
        f"{APPLE_COUNTRY}/music/most-played/10/songs.json"
    )
    response = requests.get(url, timeout=25)
    response.raise_for_status()
    return response.json()["feed"]["results"]


def send_message(chat_id, text):
    response = requests.post(
        f"{TELEGRAM_API}/sendMessage",
        json={"chat_id": chat_id, "text": text, "parse_mode": "HTML",
              "disable_web_page_preview": True},
        timeout=25,
    )
    response.raise_for_status()
    result = response.json()
    if not result.get("ok"):
        raise RuntimeError(str(result))


def main():
    # Render cron jadvali UTC bo'yicha: 04:00 UTC = O'zbekiston vaqti 09:00.
    today_uz = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    if redis.get("tm:last_daily_sent") == today_uz:
        log.info("Bugungi playlist avval yuborilgan. Takrorlanmaydi.")
        return

    songs = get_chart()
    lines = ["🌅 <b>TrendMusicUZ — kunlik TOP 10</b>\n"]
    for index, song in enumerate(songs[:10], 1):
        name = html.escape(song.get("name", "Noma'lum"))
        artist = html.escape(song.get("artistName", "Noma'lum"))
        search = quote(f"{song.get('name', '')} {song.get('artistName', '')}")
        youtube = f"https://www.youtube.com/results?search_query={search}"
        lines.append(
            f"<b>{index}. {name}</b>\n"
            f"🎤 {artist}\n"
            f'▶ <a href="{youtube}">YouTube’da tinglash</a>\n'
        )
    message = "\n".join(lines)

    subscribers = redis.smembers("tm:subscribers") or set()
    sent = 0
    failed = 0
    for chat_id in subscribers:
        try:
            send_message(chat_id, message)
            sent += 1
        except Exception:
            failed += 1
            log.exception("Foydalanuvchiga yuborilmadi: %s", chat_id)

    # Xabarlarni yuborish urinishlari tugagach, kunlik ish bajarilgan deb belgilanadi.
    redis.set("tm:last_daily_sent", today_uz)
    log.info("Kunlik TOP 10: yuborildi=%s, xato=%s", sent, failed)


if __name__ == "__main__":
    main()
