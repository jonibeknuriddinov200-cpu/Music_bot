import html
import json
import logging
import os
import random
import threading
from datetime import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from zoneinfo import ZoneInfo

import httpx
from telegram import Update
from telegram.constants import ParseMode
from telegram.ext import Application, CommandHandler, ContextTypes

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("musicbot")

TOKEN = os.environ["BOT_TOKEN"]
TZ = ZoneInfo(os.getenv("TZ_NAME", "Asia/Tashkent"))
DAILY_HOUR = int(os.getenv("DAILY_HOUR", "9"))
DB_FILE = os.getenv("DB_FILE", "users.json")
DEEZER = "https://api.deezer.com"


# ---------- saqlash: Upstash Redis (bo'lmasa JSON fayl) ----------
UP_URL = os.getenv("UPSTASH_REDIS_REST_URL")
UP_TOKEN = os.getenv("UPSTASH_REDIS_REST_TOKEN")
UP_KEY = "musicbot:users"


def _upstash(cmd: list):
    r = httpx.post(
        UP_URL, json=cmd, timeout=10,
        headers={"Authorization": f"Bearer {UP_TOKEN}"},
    )
    r.raise_for_status()
    return r.json().get("result")


def load_db() -> dict:
    if UP_URL and UP_TOKEN:
        raw = _upstash(["GET", UP_KEY])  # xato bo'lsa ma'lumot ustiga yozilmasligi uchun ataylab ushlanmaydi
        return json.loads(raw) if raw else {}
    try:
        with open(DB_FILE, encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return {}


def save_db(db: dict) -> None:
    data = json.dumps(db, ensure_ascii=False)
    if UP_URL and UP_TOKEN:
        _upstash(["SET", UP_KEY, data])
        return
    with open(DB_FILE, "w", encoding="utf-8") as f:
        f.write(data)


def get_user(db: dict, chat_id: int) -> dict:
    return db.setdefault(str(chat_id), {"favs": [], "sub": False})


# ---------- Deezer API (kalit kerak emas) ----------
async def api(path: str, **params) -> dict:
    async with httpx.AsyncClient(timeout=15) as c:
        r = await c.get(f"{DEEZER}{path}", params=params)
        r.raise_for_status()
        return r.json()


async def search_tracks(query: str, limit: int = 10) -> list[dict]:
    return (await api("/search", q=query, limit=limit)).get("data", [])


async def artist_top(name: str, limit: int = 30) -> list[dict]:
    found = (await api("/search/artist", q=name, limit=1)).get("data", [])
    if not found:
        return []
    return (await api(f"/artist/{found[0]['id']}/top", limit=limit)).get("data", [])


async def chart_tracks(limit: int = 50) -> list[dict]:
    return (await api("/chart/0/tracks", limit=limit)).get("data", [])


async def build_playlist(favs: list[str], size: int = 10) -> list[dict]:
    pool: list[dict] = []
    for name in favs:
        try:
            top = await artist_top(name)
            pool += random.sample(top, min(4, len(top)))
        except Exception as e:  # noqa: BLE001
            log.warning("artist_top %s: %s", name, e)
    random.shuffle(pool)
    picked, seen = [], set()
    for t in pool:
        if t["id"] not in seen:
            seen.add(t["id"])
            picked.append(t)
        if len(picked) >= size:
            return picked
    chart = await chart_tracks()
    random.shuffle(chart)
    for t in chart:
        if t["id"] not in seen:
            seen.add(t["id"])
            picked.append(t)
        if len(picked) >= size:
            break
    return picked


def fmt(tracks: list[dict], title: str) -> str:
    lines = [f"<b>{html.escape(title)}</b>\n"]
    for i, t in enumerate(tracks, 1):
        lines.append(
            f"{i}. {html.escape(t['artist']['name'])} — "
            f"<a href=\"{t['link']}\">{html.escape(t['title'])}</a>"
        )
    return "\n".join(lines)


async def send_tracks(ctx_bot, chat_id: int, tracks: list[dict], title: str):
    if not tracks:
        await ctx_bot.send_message(chat_id, "Hech narsa topilmadi 😕")
        return
    await ctx_bot.send_message(
        chat_id, fmt(tracks, title),
        parse_mode=ParseMode.HTML, disable_web_page_preview=True,
    )


# ---------- buyruqlar ----------
HELP = (
    "🎵 Musiqa botiga xush kelibsiz!\n\n"
    "/search <nom> — qo'shiq qidirish\n"
    "/fav <ijrochi> — sevimli ijrochi qo'shish\n"
    "/favs — sevimlilar ro'yxati\n"
    "/clear — sevimlilarni tozalash\n"
    "/recommend — hozir tavsiya olish\n"
    "/playlist — bugungi 10 ta qo'shiq\n"
    f"/subscribe — har kuni soat {DAILY_HOUR}:00 da avtomatik playlist\n"
    "/unsubscribe — obunani bekor qilish"
)


async def start(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(HELP)


async def search(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    q = " ".join(ctx.args)
    if not q:
        await update.message.reply_text("Masalan: /search Imagine Dragons Believer")
        return
    tracks = await search_tracks(q)
    await send_tracks(ctx.bot, update.effective_chat.id, tracks, f"🔎 «{q}» natijalari")


async def fav(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    name = " ".join(ctx.args).strip()
    if not name:
        await update.message.reply_text("Masalan: /fav Coldplay")
        return
    db = load_db()
    u = get_user(db, update.effective_chat.id)
    if name.lower() not in [f.lower() for f in u["favs"]]:
        u["favs"].append(name)
        save_db(db)
    await update.message.reply_text(f"✅ Qo'shildi: {name}")


async def favs(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    u = get_user(load_db(), update.effective_chat.id)
    await update.message.reply_text(
        "⭐ " + ", ".join(u["favs"]) if u["favs"] else "Hali sevimli ijrochi yo'q. /fav <ism>"
    )


async def clear(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    db = load_db()
    get_user(db, update.effective_chat.id)["favs"] = []
    save_db(db)
    await update.message.reply_text("Tozalandi.")


async def recommend(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    u = get_user(load_db(), update.effective_chat.id)
    tracks = await build_playlist(u["favs"], size=5)
    await send_tracks(ctx.bot, update.effective_chat.id, tracks, "💡 Tavsiyalar")


async def playlist(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    u = get_user(load_db(), update.effective_chat.id)
    tracks = await build_playlist(u["favs"], size=10)
    await send_tracks(ctx.bot, update.effective_chat.id, tracks, "🎧 Kunlik playlist")


async def subscribe(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    db = load_db()
    get_user(db, update.effective_chat.id)["sub"] = True
    save_db(db)
    await update.message.reply_text(f"✅ Har kuni soat {DAILY_HOUR}:00 da 10 ta qo'shiq yuboraman.")


async def unsubscribe(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    db = load_db()
    get_user(db, update.effective_chat.id)["sub"] = False
    save_db(db)
    await update.message.reply_text("Obuna bekor qilindi.")


async def daily_job(ctx: ContextTypes.DEFAULT_TYPE):
    db = load_db()
    for chat_id, u in db.items():
        if not u.get("sub"):
            continue
        try:
            tracks = await build_playlist(u["favs"], size=10)
            await send_tracks(ctx.bot, int(chat_id), tracks, "🎧 Bugungi playlist")
        except Exception as e:  # noqa: BLE001
            log.warning("daily %s: %s", chat_id, e)


# ---------- Render uchun health-check server ----------
class Health(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"ok")

    def log_message(self, *a):
        pass


def run_health():
    port = int(os.getenv("PORT", "10000"))
    HTTPServer(("0.0.0.0", port), Health).serve_forever()


def main():
    threading.Thread(target=run_health, daemon=True).start()
    app = Application.builder().token(TOKEN).build()
    for name, fn in [
        ("start", start), ("help", start), ("search", search), ("fav", fav),
        ("favs", favs), ("clear", clear), ("recommend", recommend),
        ("playlist", playlist), ("subscribe", subscribe), ("unsubscribe", unsubscribe),
    ]:
        app.add_handler(CommandHandler(name, fn))
    app.job_queue.run_daily(daily_job, time=time(DAILY_HOUR, 0, tzinfo=TZ))
    app.run_polling()


if __name__ == "__main__":
    main()
