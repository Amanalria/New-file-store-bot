"""
config.py — Render/Environment Variable ready version
Render pe deploy karte waqt ye config use karo
"""
import os

# ─── BOT ───────────────────────────────────────────
BOT_TOKEN    = os.environ.get("BOT_TOKEN", "")
BOT_USERNAME = os.environ.get("BOT_USERNAME", "")
OWNER_ID     = int(os.environ.get("OWNER_ID", "0"))

# ─── CHANNELS ──────────────────────────────────────
DB_CHANNEL_ID      = int(os.environ.get("DB_CHANNEL_ID", "0"))
LOG_CHANNEL_ID_RAW = os.environ.get("LOG_CHANNEL_ID", "")
LOG_CHANNEL_ID     = int(LOG_CHANNEL_ID_RAW) if LOG_CHANNEL_ID_RAW else None

# ─── MONGODB ───────────────────────────────────────
MONGO_URI = os.environ.get("MONGO_URI", "")
DB_NAME   = os.environ.get("DB_NAME", "filebot")

# ─── SHORTENER ─────────────────────────────────────
SHORTENER_API_KEY = os.environ.get("SHORTENER_API_KEY", "")
SHORTENER_SITE    = os.environ.get("SHORTENER_SITE", "shrinkme.io")

# ─── TOKEN ─────────────────────────────────────────
DEFAULT_TOKEN_HOURS = int(os.environ.get("DEFAULT_TOKEN_HOURS", "3"))
