# 🚀 Render.com pe Bot Deploy karne ka Poora Guide

---

## ✅ Pehle ye cheezein ready rakho:

- [ ] GitHub account (free) — github.com
- [ ] Render account (free) — render.com
- [ ] MongoDB URI (tumhara wala)
- [ ] Bot Token (@BotFather se)
- [ ] Shortener API Key
- [ ] DB Channel ID

---

## 📁 STEP 1 — Files Taiyar Karo

Apne computer pe ek folder banao: `telegram_filebot`

Usme ye files rakho:
```
telegram_filebot/
├── bot.py
├── database.py
├── shortener.py
├── config.py
├── requirements.txt
└── Procfile
```

---

## ⚠️ STEP 2 — config.py ko Environment-Ready Banao

Render pe token/password directly code mein nahi rakhte — 
Environment Variables use karte hain (secure rehta hai).

**config.py ko ye replace karo:**

```python
import os

BOT_TOKEN          = os.environ.get("BOT_TOKEN", "")
BOT_USERNAME       = os.environ.get("BOT_USERNAME", "")
OWNER_ID           = int(os.environ.get("OWNER_ID", "0"))
DB_CHANNEL_ID      = int(os.environ.get("DB_CHANNEL_ID", "0"))
LOG_CHANNEL_ID_RAW = os.environ.get("LOG_CHANNEL_ID", "")
LOG_CHANNEL_ID     = int(LOG_CHANNEL_ID_RAW) if LOG_CHANNEL_ID_RAW else None
MONGO_URI          = os.environ.get("MONGO_URI", "")
DB_NAME            = os.environ.get("DB_NAME", "filebot")
SHORTENER_API_KEY  = os.environ.get("SHORTENER_API_KEY", "")
SHORTENER_SITE     = os.environ.get("SHORTENER_SITE", "shrinkme.io")
DEFAULT_TOKEN_HOURS = int(os.environ.get("DEFAULT_TOKEN_HOURS", "3"))
```

---

## 📤 STEP 3 — GitHub pe Upload Karo

### Option A — GitHub Website se (Easy)

1. **github.com** kholo → Login karo
2. Top-right `+` button → **"New repository"**
3. Repository name: `telegram-filebot`
4. **Private** select karo (important!)
5. **"Create repository"** dabao
6. Phir page pe `uploading an existing file` link dikhega — click karo
7. Apne saare files drag & drop karo
8. Neeche **"Commit changes"** dabao ✅

### Option B — Git Command Line se

```bash
cd telegram_filebot
git init
git add .
git commit -m "Initial commit"
git branch -M main
git remote add origin https://github.com/TUMHARA_USERNAME/telegram-filebot.git
git push -u origin main
```

---

## 🌐 STEP 4 — Render Account Banao

1. **render.com** kholo
2. **"Get Started for Free"** → Sign up with GitHub ← (GitHub wala option choose karo, easy hoga)
3. GitHub se authorize karo

---

## 🚀 STEP 5 — Render pe New Service Banao

1. Render Dashboard pe jao
2. **"New +"** button dabao
3. **"Web Service"** select karo
4. **"Connect a repository"** → Tumhara `telegram-filebot` repo select karo
5. **"Connect"** dabao

---

## ⚙️ STEP 6 — Service Settings Bharo

Ye settings carefully bharo:

| Field | Value |
|-------|-------|
| **Name** | telegram-filebot |
| **Region** | Singapore (Asia ke liye best) |
| **Branch** | main |
| **Runtime** | Python 3 |
| **Build Command** | `pip install -r requirements.txt` |
| **Start Command** | `python bot.py` |
| **Instance Type** | **Free** |

---

## 🔐 STEP 7 — Environment Variables Daalo

Ye SABSE IMPORTANT step hai!

Render settings mein neeche scroll karo → **"Environment Variables"** section

**"Add Environment Variable"** dabao aur ek ek karke ye daalo:

```
KEY                     VALUE
───────────────────────────────────────────────────
BOT_TOKEN               7123456789:AAFabc...
BOT_USERNAME            YourBotUsername
OWNER_ID                987654321
DB_CHANNEL_ID           -1001234567890
MONGO_URI               mongodb+srv://user:pass@cluster...
DB_NAME                 filebot
SHORTENER_API_KEY       your_api_key_here
SHORTENER_SITE          shrinkme.io
DEFAULT_TOKEN_HOURS     3
LOG_CHANNEL_ID          (khali chodo agar nahi chahiye)
```

⚠️ BOT_USERNAME mein @ mat lagao!
⚠️ OWNER_ID sirf number hona chahiye

---

## ▶️ STEP 8 — Deploy!

1. Saari settings ke baad neeche **"Create Web Service"** dabao
2. Render build shuru karega — 2-3 minute lagenge
3. Logs mein ye dikhega:
   ```
   🤖 Bot started! MongoDB connected.
   ```
4. Matlab bot chal gaya! ✅

---

## 😴 STEP 9 — Sleep Problem Fix Karo (FREE TIER)

Render ka free tier 15 minute inactivity ke baad **sleep** ho jaata hai.
Bot band ho jaata hai! Fix karna zaroori hai.

### UptimeRobot se Fix karo (Free):

1. **uptimerobot.com** pe free account banao
2. **"Add New Monitor"** dabao
3. Settings:
   - Monitor Type: **HTTP(S)**
   - Friendly Name: `My Telegram Bot`
   - URL: Tumhara Render URL (e.g. `https://telegram-filebot.onrender.com`)
   - Monitoring Interval: **5 minutes**
4. **"Create Monitor"** dabao ✅

Ab bot hamesha active rahega!

### Bot mein bhi ek health endpoint add karo:

`bot.py` ke andar `main()` function se pehle ye code add karo:

```python
from aiohttp import web
import threading

async def health(request):
    return web.Response(text="Bot is running! ✅")

def run_health_server():
    app = web.Application()
    app.router.add_get("/", health)
    port = int(os.environ.get("PORT", 8080))
    web.run_app(app, host="0.0.0.0", port=port)

# main() se pehle:
health_thread = threading.Thread(target=run_health_server, daemon=True)
health_thread.start()
```

Aur `bot.py` ke top mein add karo:
```python
import os
```

---

## 🔄 STEP 10 — Code Update Kaise Karo?

Agar bot mein koi change karna ho:

1. File edit karo apne computer pe
2. GitHub pe updated file upload karo
3. Render **automatically** redeploy karega! (Auto-Deploy on by default)

---

## ❌ Common Errors aur Fix

| Error | Fix |
|-------|-----|
| `ModuleNotFoundError` | requirements.txt check karo |
| `Invalid token` | BOT_TOKEN environment variable check karo |
| `MongoDB connection failed` | MONGO_URI sahi paste kiya? |
| Bot respond nahi kar raha | UptimeRobot setup karo (Step 9) |
| `OWNER_ID invalid` | Sirf number hona chahiye, koi quote nahi |

---

## 📊 Render Dashboard se Logs Dekhna

1. Render Dashboard → Tumhari service
2. **"Logs"** tab pe click karo
3. Real-time logs dikhenge
4. Agar koi error ho to wahan dikhe ga

---

## ✅ Final Checklist

- [ ] config.py → os.environ wala version use kiya
- [ ] GitHub pe saari files upload ki
- [ ] Render service banai (Python, Free tier)
- [ ] Saare Environment Variables daale
- [ ] Deploy kiya aur logs mein "Bot started" dekha
- [ ] UptimeRobot setup kiya
- [ ] Bot ko Telegram pe test kiya — /start bheja

---

🎉 **Bot taiyar hai! Ab share karo apna bot link!**
