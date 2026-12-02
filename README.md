# TrendMusicUZ

O'zbekcha Telegram musiqa bot: Apple Music chart TOP 10, musiqa qidirish, kunlik obuna va Upstash Redis saqlovi.

## Fayllar
- `app.py` — Telegram webhook va bot.
- `daily.py` — obunachilarga kunlik TOP 10 yuborish uchun Render Cron Job.
- `requirements.txt` — Python kutubxonalari.
- `env_example.txt` — kerakli maxfiy sozlamalar namunasi.

## 1. Telegram bot
1. Telegramda [@BotFather](https://t.me/BotFather) ni oching.
2. `/newbot` yuboring va bot yarating.
3. Bot tokenini xavfsiz joyda saqlang. Uni GitHub'ga joylamang.

## 2. Upstash Redis
1. [Upstash Console](https://console.upstash.com/) ga kiring.
2. Redis database yarating.
3. Database sahifasidagi REST API / Connect bo'limidan quyidagilarni oling:
   - `UPSTASH_REDIS_REST_URL`
   - `UPSTASH_REDIS_REST_TOKEN`
4. Bu qiymatlarni Render Environment Variables ga kiriting. Tokenni ommaga bermang.

Redis botning Telegram chat ID obunachilarini va oxirgi kunlik yuborish sanasini saqlaydi.

## 3. GitHub
1. [GitHub](https://github.com/) da `TrendMusicUZ` nomli repository yarating.
2. Ushbu loyihadagi fayllarni repository root qismiga yuklang.
3. `env_example.txt` dagi haqiqiy maxfiy tokenlarni to'ldirmang va `.env` faylini yuklamang.

## 4. Render Web Service
1. [Render Dashboard](https://dashboard.render.com/) -> New -> Web Service.
2. GitHub repository `TrendMusicUZ` ni ulang.
3. Runtime: Python.
4. Build Command: `pip install -r requirements.txt`
5. Start Command: `gunicorn --workers 1 --threads 4 --timeout 120 app:app`
6. Environment Variables ga quyidagilarni kiriting:

| Key | Value |
|---|---|
| `BOT_TOKEN` | BotFather token |
| `WEBHOOK_SECRET` | O'zingiz yaratgan uzun tasodifiy kalit |
| `WEBHOOK_URL` | Render bergan `https://...onrender.com` URL |
| `UPSTASH_REDIS_REST_URL` | Upstash REST URL |
| `UPSTASH_REDIS_REST_TOKEN` | Upstash REST token |
| `APPLE_COUNTRY` | `us` |

7. Deploy qiling. Render loglarida webhook o'rnatilganini tekshiring.
8. `https://YOUR-SERVICE.onrender.com/health` sahifasida `{"redis":"connected","status":"ok"}` chiqishi kerak.

## 5. Render Cron Job — har kuni 09:00 Toshkent vaqti
Render Cron Job jadvali UTC bo'yicha ishlaydi. Toshkent UTC+5, shuning uchun 09:00 Toshkent = 04:00 UTC.

1. Render Dashboard -> New -> Cron Job.
2. Xuddi shu GitHub repository ni tanlang.
3. Build Command: `pip install -r requirements.txt`
4. Command: `python daily.py`
5. Schedule: `0 4 * * *`
6. Quyidagi Environment Variables ni ham qo'shing:
   - `BOT_TOKEN`
   - `UPSTASH_REDIS_REST_URL`
   - `UPSTASH_REDIS_REST_TOKEN`
   - `APPLE_COUNTRY=us`
7. Cron Job ni yarating.

Eslatma: Render Cron Job alohida xizmat va uning narxi ishlash vaqtiga qarab hisoblanadi; Render tariflarini ishga tushirishdan oldin tekshiring. Bepul Web Service uxlab qolishi mumkin, lekin Cron Job alohida jadvalda ishlaydi.

## 6. Botdan foydalanish
- `/start` — botni ochish va kunlik obunaga yozilish.
- `/today` — hozirgi TOP 10.
- `/search artist yoki qo'shiq` — qidirish.
- `/stop` — kunlik obunani bekor qilish.

Menyu tugmalari ham mavjud.

## Muhim
- Hozirgi chart `APPLE_COUNTRY=us` bilan AQSH Apple Music chartini oladi. O'zbekiston charti kerak bo'lsa, Render'dagi `APPLE_COUNTRY` qiymatini `uz` qilib sinab ko'ring; Apple RSS API da mamlakat charti mavjudligi natijaga bog'liq.
- Bot qo'shiq fayllarini yuklab bermaydi; YouTube qidiruv va Apple Music havolalarini beradi.
- Hech qachon `BOT_TOKEN` yoki Upstash tokenlarini chatga, screenshotga yoki ochiq GitHub repositoryga joylamang.
