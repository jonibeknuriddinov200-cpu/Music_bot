# Music Telegram Bot

Qo'shiq qidiradi, tavsiya beradi va har kuni 10 ta qo'shiqlik playlist yuboradi (Deezer API, kalit shart emas).

## Ishga tushirish
1. @BotFather orqali bot yarating va tokenni oling.
2. GitHub'ga yuklang:
   git init && git add . && git commit -m "init"
   git branch -M main
   git remote add origin https://github.com/<username>/music-bot.git
   git push -u origin main
3. Render.com → New → Web Service → GitHub repo'ni tanlang.
   Build: pip install -r requirements.txt
   Start: python bot.py
   Environment: BOT_TOKEN = <token>
4. (Free plan uchun) UptimeRobot bilan Render URL'ini har 5 daqiqada ping qiling.

## Upstash (doimiy saqlash)
1. upstash.com → Create Database (Redis, bepul).
2. REST API bo'limidan `UPSTASH_REDIS_REST_URL` va `UPSTASH_REDIS_REST_TOKEN` ni oling.
3. Render → Environment'ga ikkalasini ham qo'shing. Qo'shilmasa bot JSON faylga saqlaydi.
