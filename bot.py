#!/usr/bin/env python3
"""
🤖 Telegram File Storage Bot
Token via URL Shortener | MongoDB | Force Sub | Batch | Admin Panel
Render-ready with health server (no sleep!)
"""

import os, time, uuid, logging, asyncio, threading
from datetime import datetime, timedelta
from aiohttp import web

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application, CommandHandler, MessageHandler,
    CallbackQueryHandler, filters, ContextTypes
)

import database as db
from shortener import shorten
from config import (
    BOT_TOKEN, BOT_USERNAME, OWNER_ID,
    DB_CHANNEL_ID, LOG_CHANNEL_ID, DEFAULT_TOKEN_HOURS
)

logging.basicConfig(
    format="%(asctime)s | %(levelname)s | %(message)s",
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# ══════════════════════════════════════════════════════════════════════════════
#  HEALTH SERVER — Render ke liye zaroori (sleep band karta hai)
# ══════════════════════════════════════════════════════════════════════════════

async def health_check(request):
    return web.Response(text="✅ Bot is alive and running!")

def run_health_server():
    """Alag thread mein HTTP server chalaao — UptimeRobot ping karega isko."""
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    app  = web.Application()
    app.router.add_get("/", health_check)
    port = int(os.environ.get("PORT", 8080))
    logger.info(f"🌐 Health server starting on port {port}")
    web.run_app(app, host="0.0.0.0", port=port, loop=loop)

# ══════════════════════════════════════════════════════════════════════════════
#  HELPERS
# ══════════════════════════════════════════════════════════════════════════════

def get_file_id(message):
    for attr in ["document", "video", "audio", "animation", "voice", "video_note", "sticker"]:
        media = getattr(message, attr, None)
        if media:
            return media.file_id, attr, getattr(media, "file_size", 0)
    if message.photo:
        p = message.photo[-1]
        return p.file_id, "photo", p.file_size or 0
    return None, None, 0

def size_fmt(size: int) -> str:
    for unit in ["B", "KB", "MB", "GB"]:
        if size < 1024:
            return f"{size:.1f} {unit}"
        size /= 1024
    return f"{size:.1f} TB"

def is_owner_or_admin(user_id: int) -> bool:
    return user_id == OWNER_ID or db.is_admin(user_id)

# ── Force Subscribe ──────────────────────────────────────────────────────────

async def check_force_sub(user_id: int, bot) -> bool:
    channels = db.get_force_sub_channels()
    for ch in channels:
        try:
            m = await bot.get_chat_member(ch, user_id)
            if m.status in ["left", "kicked"]:
                return False
        except Exception:
            pass
    return True

async def send_force_sub_msg(update: Update, context: ContextTypes.DEFAULT_TYPE):
    channels = db.get_force_sub_channels()
    buttons  = []
    for ch in channels:
        try:
            chat   = await context.bot.get_chat(ch)
            invite = await context.bot.export_chat_invite_link(ch)
            buttons.append([InlineKeyboardButton(f"📢 Join — {chat.title}", url=invite)])
        except Exception:
            buttons.append([InlineKeyboardButton("📢 Join Channel", url=f"https://t.me/c/{str(ch).lstrip('-100')}")])
    buttons.append([InlineKeyboardButton("✅ Done, I Joined!", callback_data="check_sub")])
    await update.message.reply_text(
        "🔒 *Access Restricted!*\n\nPehle hamare channel join karo, phir bot use karo.",
        reply_markup=InlineKeyboardMarkup(buttons),
        parse_mode="Markdown"
    )

# ══════════════════════════════════════════════════════════════════════════════
#  TOKEN FLOW
# ══════════════════════════════════════════════════════════════════════════════

async def send_token_link(update: Update, context: ContextTypes.DEFAULT_TYPE, edit=False):
    user = update.effective_user or update.callback_query.from_user

    verify_code = uuid.uuid4().hex
    code_expiry = datetime.utcnow() + timedelta(minutes=15)
    db.save_verify_code(verify_code, user.id, code_expiry)

    destination = f"https://t.me/{BOT_USERNAME}?start=verify_{verify_code}"
    short_url   = await shorten(destination)

    duration = db.get_setting("token_duration_hours", DEFAULT_TOKEN_HOURS)
    text = (
        f"🪙 *Token Prapt Karo!*\n\n"
        f"Neeche diye link par click karo.\n"
        f"Shortener ke steps complete karo.\n"
        f"Phir automatically token activate ho jayega! ✅\n\n"
        f"⏱ Token Duration: *{duration} hours*\n"
        f"⚠️ Link 15 minute mein expire hogi."
    )
    kb = [[InlineKeyboardButton("🔗 Token Link — Click Here", url=short_url)]]

    if edit and update.callback_query:
        await update.callback_query.edit_message_text(
            text, reply_markup=InlineKeyboardMarkup(kb), parse_mode="Markdown"
        )
    else:
        await update.effective_message.reply_text(
            text, reply_markup=InlineKeyboardMarkup(kb), parse_mode="Markdown"
        )

async def send_token_required(update: Update, context: ContextTypes.DEFAULT_TYPE):
    kb = [[InlineKeyboardButton("🪙 Token Lo — Click Here", callback_data="get_token")]]
    await update.effective_message.reply_text(
        "⏳ *Token Expire Ho Gaya!*\n\nBot use karne ke liye naya token lo.",
        reply_markup=InlineKeyboardMarkup(kb),
        parse_mode="Markdown"
    )

# ══════════════════════════════════════════════════════════════════════════════
#  /START
# ══════════════════════════════════════════════════════════════════════════════

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    db.add_user(user.id, user.username or "", user.first_name or "")
    args = context.args or []

    # Verify code from shortener
    if args and args[0].startswith("verify_"):
        verify_code = args[0][7:]
        uid = db.pop_verify_code(verify_code)
        if uid and uid == user.id:
            duration = int(db.get_setting("token_duration_hours", DEFAULT_TOKEN_HOURS))
            expiry   = datetime.utcnow() + timedelta(hours=duration)
            db.set_user_token(user.id, str(uuid.uuid4()), expiry)
            kb = [[InlineKeyboardButton("🏠 Home", callback_data="home")]]
            await update.message.reply_text(
                f"✅ *Token Activate Ho Gaya!*\n\n"
                f"🕐 Duration: *{duration} hours*\n"
                f"⏰ Expires: `{expiry.strftime('%Y-%m-%d %H:%M')} UTC`\n\n"
                f"Ab koi bhi file send karo — permanent link milegi! 📦",
                reply_markup=InlineKeyboardMarkup(kb),
                parse_mode="Markdown"
            )
        else:
            kb = [[InlineKeyboardButton("🪙 Naya Token Lo", callback_data="get_token")]]
            await update.message.reply_text(
                "❌ *Link invalid ya expire ho gayi!*\n\nNaya token generate karo.",
                reply_markup=InlineKeyboardMarkup(kb),
                parse_mode="Markdown"
            )
        return

    # File retrieval
    if args and args[0].startswith("file_"):
        await retrieve_file(update, context, args[0][5:])
        return

    # Force Sub check
    if not await check_force_sub(user.id, context.bot):
        await send_force_sub_msg(update, context)
        return

    # Token check
    if not db.token_is_valid(user.id):
        duration = db.get_setting("token_duration_hours", DEFAULT_TOKEN_HOURS)
        kb = [[InlineKeyboardButton("🪙 Token Lo — Click Here", callback_data="get_token")]]
        await update.message.reply_text(
            f"👋 Welcome, *{user.first_name}*!\n\n"
            f"🤖 Main ek *File Storage Bot* hoon.\n"
            f"📦 Files store karo & permanent share link pao!\n\n"
            f"━━━━━━━━━━━━━━━━━━━━\n"
            f"⚠️ Bot use karne ke liye *token* chahiye.\n"
            f"🕐 Token: *{duration} hours* ke liye valid.\n"
            f"━━━━━━━━━━━━━━━━━━━━",
            reply_markup=InlineKeyboardMarkup(kb),
            parse_mode="Markdown"
        )
        return

    # Home screen
    token_doc = db.get_user_token(user.id)
    remaining = ""
    if token_doc:
        diff = token_doc["expires_at"] - datetime.utcnow()
        hrs  = max(0, int(diff.total_seconds() // 3600))
        mins = max(0, int((diff.total_seconds() % 3600) // 60))
        remaining = f"⏳ Token: *{hrs}h {mins}m* baaki\n"

    kb = [
        [InlineKeyboardButton("📦 Batch Mode", callback_data="start_batch"),
         InlineKeyboardButton("ℹ️ Help",        callback_data="help")]
    ]
    await update.message.reply_text(
        f"✅ Welcome, *{user.first_name}*!\n\n"
        f"{remaining}"
        f"━━━━━━━━━━━━━━━━━━━━\n"
        f"📂 Koi bhi file bhejo → permanent link milegi!\n"
        f"🔗 All types: docs, video, audio, images...",
        reply_markup=InlineKeyboardMarkup(kb),
        parse_mode="Markdown"
    )

# ══════════════════════════════════════════════════════════════════════════════
#  FILE UPLOAD
# ══════════════════════════════════════════════════════════════════════════════

batch_sessions: dict[int, list] = {}

async def handle_file(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    if db.is_banned(user.id):
        await update.message.reply_text("🚫 Aap banned hain.")
        return
    if not await check_force_sub(user.id, context.bot):
        await send_force_sub_msg(update, context)
        return
    if not db.token_is_valid(user.id):
        await send_token_required(update, context)
        return

    file_id, file_type, file_size = get_file_id(update.message)
    if not file_id:
        return

    doc       = getattr(update.message, "document", None)
    file_name = doc.file_name if doc else f"{file_type}_{int(time.time())}"

    try:
        forwarded = await update.message.forward(DB_CHANNEL_ID)
        msg_id    = forwarded.message_id
    except Exception as e:
        await update.message.reply_text(f"❌ Storage error: {e}")
        return

    code = uuid.uuid4().hex[:10].upper()
    link = f"https://t.me/{BOT_USERNAME}?start=file_{code}"
    db.save_file(code, file_id, file_type, file_name, file_size, user.id, msg_id)

    # Batch mode?
    if user.id in batch_sessions:
        batch_sessions[user.id].append(code)
        count = len(batch_sessions[user.id])
        kb = [[InlineKeyboardButton(f"✅ Done ({count} files)", callback_data="batch_done"),
               InlineKeyboardButton("❌ Cancel", callback_data="batch_cancel")]]
        await update.message.reply_text(
            f"📦 File *{count}* batch mein add!\n`{file_name}`",
            reply_markup=InlineKeyboardMarkup(kb),
            parse_mode="Markdown"
        )
        return

    kb = [
        [InlineKeyboardButton("🔗 Share Link", url=link)],
        [InlineKeyboardButton("🗑 Delete", callback_data=f"delfile_{code}")]
    ]
    await update.message.reply_text(
        f"✅ *File Saved!*\n\n"
        f"📄 `{file_name}`\n"
        f"💾 `{size_fmt(file_size)}`\n\n"
        f"🔗 *Share Link:*\n`{link}`",
        reply_markup=InlineKeyboardMarkup(kb),
        parse_mode="Markdown"
    )

    if LOG_CHANNEL_ID:
        try:
            await context.bot.send_message(
                LOG_CHANNEL_ID,
                f"📥 <b>New File</b>\n"
                f"👤 {user.mention_html()} (<code>{user.id}</code>)\n"
                f"📄 {file_name} | {size_fmt(file_size)}\n"
                f"🔗 {link}",
                parse_mode="HTML"
            )
        except Exception:
            pass

# ══════════════════════════════════════════════════════════════════════════════
#  FILE RETRIEVAL
# ══════════════════════════════════════════════════════════════════════════════

async def retrieve_file(update: Update, context: ContextTypes.DEFAULT_TYPE, code: str):
    user = update.effective_user
    if db.is_banned(user.id):
        return
    if not await check_force_sub(user.id, context.bot):
        await send_force_sub_msg(update, context)
        return
    if not db.token_is_valid(user.id):
        await send_token_required(update, context)
        return

    if code.startswith("BATCH_"):
        batch = db.get_batch(code)
        if not batch:
            await update.message.reply_text("❌ Batch nahi mili.")
            return
        await update.message.reply_text(f"📦 *{len(batch['codes'])}* files bhej raha hoon...", parse_mode="Markdown")
        for c in batch["codes"]:
            fd = db.get_file(c)
            if fd:
                try:
                    await context.bot.copy_message(
                        chat_id=update.effective_chat.id,
                        from_chat_id=DB_CHANNEL_ID,
                        message_id=fd["channel_msg_id"]
                    )
                    await asyncio.sleep(0.5)
                except Exception:
                    pass
        return

    fd = db.get_file(code)
    if not fd:
        await update.message.reply_text("❌ File nahi mili ya delete ho gayi.")
        return
    try:
        await context.bot.copy_message(
            chat_id=update.effective_chat.id,
            from_chat_id=DB_CHANNEL_ID,
            message_id=fd["channel_msg_id"]
        )
    except Exception as e:
        await update.message.reply_text(f"❌ Error: {e}")

# ══════════════════════════════════════════════════════════════════════════════
#  BATCH
# ══════════════════════════════════════════════════════════════════════════════

async def batch_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    if not db.token_is_valid(user.id):
        await send_token_required(update, context)
        return
    batch_sessions[user.id] = []
    kb = [[InlineKeyboardButton("✅ Done", callback_data="batch_done"),
           InlineKeyboardButton("❌ Cancel", callback_data="batch_cancel")]]
    await update.message.reply_text(
        "📦 *Batch Mode Active!*\n\nFiles bhejo → Done dabao → Ek link milega!",
        reply_markup=InlineKeyboardMarkup(kb),
        parse_mode="Markdown"
    )

# ══════════════════════════════════════════════════════════════════════════════
#  ADMIN COMMANDS
# ══════════════════════════════════════════════════════════════════════════════

async def admin_panel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_owner_or_admin(update.effective_user.id):
        return
    duration    = db.get_setting("token_duration_hours", DEFAULT_TOKEN_HOURS)
    total_users = db.count_users()
    total_files = db.count_files()
    kb = [
        [InlineKeyboardButton("⏱ 3h",  callback_data="set_token_3"),
         InlineKeyboardButton("⏱ 12h", callback_data="set_token_12"),
         InlineKeyboardButton("⏱ 24h", callback_data="set_token_24")],
        [InlineKeyboardButton("📢 Force Sub",  callback_data="forcesub_list"),
         InlineKeyboardButton("👥 Users",      callback_data="admin_users")],
        [InlineKeyboardButton("📣 Broadcast",  callback_data="admin_broadcast")]
    ]
    await update.message.reply_text(
        f"🛠 *Admin Panel*\n"
        f"━━━━━━━━━━━━━━━━━━━━\n"
        f"👥 Total Users : *{total_users}*\n"
        f"📂 Total Files : *{total_files}*\n"
        f"⏱ Token       : *{duration} hours*\n"
        f"━━━━━━━━━━━━━━━━━━━━",
        reply_markup=InlineKeyboardMarkup(kb),
        parse_mode="Markdown"
    )

async def user_count(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_owner_or_admin(update.effective_user.id):
        return
    await update.message.reply_text(f"👥 Total users: *{db.count_users()}*", parse_mode="Markdown")

async def add_admin_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != OWNER_ID:
        return
    if not context.args:
        await update.message.reply_text("Usage: /addadmin <user_id>")
        return
    db.add_admin(int(context.args[0]))
    await update.message.reply_text(f"✅ Admin added: `{context.args[0]}`", parse_mode="Markdown")

async def remove_admin_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != OWNER_ID:
        return
    if not context.args:
        await update.message.reply_text("Usage: /removeadmin <user_id>")
        return
    db.remove_admin(int(context.args[0]))
    await update.message.reply_text(f"✅ Admin removed: `{context.args[0]}`", parse_mode="Markdown")

async def ban_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_owner_or_admin(update.effective_user.id):
        return
    if not context.args:
        await update.message.reply_text("Usage: /ban <user_id>")
        return
    uid = int(context.args[0])
    db.ban_user(uid)
    await update.message.reply_text(f"🚫 Banned: `{uid}`", parse_mode="Markdown")
    try:
        await context.bot.send_message(uid, "🚫 Aapko ban kar diya gaya hai.")
    except Exception:
        pass

async def unban_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_owner_or_admin(update.effective_user.id):
        return
    if not context.args:
        await update.message.reply_text("Usage: /unban <user_id>")
        return
    uid = int(context.args[0])
    db.unban_user(uid)
    await update.message.reply_text(f"✅ Unbanned: `{uid}`", parse_mode="Markdown")

async def forcesub_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_owner_or_admin(update.effective_user.id):
        return
    if not context.args:
        await update.message.reply_text(
            "Usage:\n/forcesub add <ch_id>\n/forcesub remove <ch_id>\n/forcesub list"
        )
        return
    action = context.args[0].lower()
    if action == "add" and len(context.args) > 1:
        db.add_force_sub(int(context.args[1]))
        await update.message.reply_text(f"✅ Added: `{context.args[1]}`", parse_mode="Markdown")
    elif action == "remove" and len(context.args) > 1:
        db.remove_force_sub(int(context.args[1]))
        await update.message.reply_text(f"✅ Removed: `{context.args[1]}`", parse_mode="Markdown")
    elif action == "list":
        chs  = db.get_force_sub_channels()
        text = "📢 Force Sub:\n" + ("\n".join([f"• `{c}`" for c in chs]) if chs else "None")
        await update.message.reply_text(text, parse_mode="Markdown")

async def broadcast_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_owner_or_admin(update.effective_user.id):
        return
    if not context.args:
        await update.message.reply_text("Usage: /broadcast <message>")
        return
    msg_text = " ".join(context.args)
    users    = db.get_all_users()
    sent, failed = 0, 0
    status   = await update.message.reply_text(f"📣 Broadcasting to {len(users)} users...")
    for uid in users:
        try:
            await context.bot.send_message(uid, msg_text)
            sent += 1
        except Exception:
            failed += 1
        await asyncio.sleep(0.04)
    await status.edit_text(f"✅ Done!\n✅ Sent: {sent}\n❌ Failed: {failed}")

async def genlink(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_owner_or_admin(update.effective_user.id):
        return
    if not context.args:
        await update.message.reply_text("Usage: /genlink <message_id>")
        return
    try:
        msg_id = int(context.args[0])
        msg    = await context.bot.forward_message(
            chat_id=update.effective_chat.id,
            from_chat_id=DB_CHANNEL_ID,
            message_id=msg_id
        )
        file_id, file_type, file_size = get_file_id(msg)
        doc       = getattr(msg, "document", None)
        file_name = doc.file_name if doc else f"{file_type}_{msg_id}"
        code      = uuid.uuid4().hex[:10].upper()
        db.save_file(code, file_id, file_type, file_name, file_size, update.effective_user.id, msg_id)
        link = f"https://t.me/{BOT_USERNAME}?start=file_{code}"
        await update.message.reply_text(f"🔗 `{link}`", parse_mode="Markdown")
    except Exception as e:
        await update.message.reply_text(f"❌ Error: {e}")

# ══════════════════════════════════════════════════════════════════════════════
#  CALLBACK HANDLER
# ══════════════════════════════════════════════════════════════════════════════

async def callback_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    data  = query.data
    user  = query.from_user
    await query.answer()

    if data == "get_token":
        await send_token_link(update, context, edit=True)

    elif data == "check_sub":
        if await check_force_sub(user.id, context.bot):
            await query.edit_message_text("✅ Verified! /start dabao.")
        else:
            await query.answer("❌ Abhi join nahi kiya!", show_alert=True)

    elif data == "home":
        await query.edit_message_text("✅ Token active! Koi bhi file bhejo 📦")

    elif data == "help":
        await query.edit_message_text(
            "ℹ️ *Help*\n\n"
            "📤 File bhejo → permanent link\n"
            "📦 /batch → multiple files, ek link\n"
            "🔗 /genlink → DB se link (admin)\n"
            "📣 /broadcast → sab ko message (admin)\n"
            "🚫 /ban /unban → users (admin)\n"
            "📢 /forcesub → channels (admin)",
            parse_mode="Markdown"
        )

    elif data == "start_batch":
        batch_sessions[user.id] = []
        kb = [[InlineKeyboardButton("✅ Done", callback_data="batch_done"),
               InlineKeyboardButton("❌ Cancel", callback_data="batch_cancel")]]
        await query.edit_message_text(
            "📦 *Batch Mode!*\n\nFiles bhejo, phir Done dabao.",
            reply_markup=InlineKeyboardMarkup(kb),
            parse_mode="Markdown"
        )

    elif data == "batch_done":
        codes = batch_sessions.pop(user.id, [])
        if not codes:
            await query.edit_message_text("❌ Batch mein koi file nahi.")
            return
        batch_code = "BATCH_" + uuid.uuid4().hex[:8].upper()
        db.save_batch(batch_code, codes, user.id)
        link = f"https://t.me/{BOT_USERNAME}?start=file_{batch_code}"
        await query.edit_message_text(
            f"✅ *Batch Ready!*\n\n📦 Files: *{len(codes)}*\n🔗\n`{link}`",
            parse_mode="Markdown"
        )

    elif data == "batch_cancel":
        batch_sessions.pop(user.id, None)
        await query.edit_message_text("❌ Batch cancelled.")

    elif data.startswith("delfile_"):
        db.delete_file(data[8:])
        await query.edit_message_text("🗑 File deleted.")

    elif data.startswith("set_token_"):
        if not is_owner_or_admin(user.id):
            await query.answer("❌ Not authorized!", show_alert=True)
            return
        hours = int(data.split("_")[-1])
        db.set_setting("token_duration_hours", hours)
        await query.answer(f"✅ Token: {hours} hours!", show_alert=True)

    elif data == "forcesub_list":
        if not is_owner_or_admin(user.id):
            return
        chs  = db.get_force_sub_channels()
        text = "📢 *Force Sub:*\n" + ("\n".join([f"• `{c}`" for c in chs]) if chs else "None")
        await query.edit_message_text(text, parse_mode="Markdown")

# ══════════════════════════════════════════════════════════════════════════════
#  MAIN
# ══════════════════════════════════════════════════════════════════════════════

def main():
    db.init_db()

    # Health server — Render pe sleep rokne ke liye
    health_thread = threading.Thread(target=run_health_server, daemon=True)
    health_thread.start()

    app = Application.builder().token(BOT_TOKEN).build()

    app.add_handler(CommandHandler("start",       start))
    app.add_handler(CommandHandler("admin",       admin_panel))
    app.add_handler(CommandHandler("users",       user_count))
    app.add_handler(CommandHandler("broadcast",   broadcast_cmd))
    app.add_handler(CommandHandler("ban",         ban_cmd))
    app.add_handler(CommandHandler("unban",       unban_cmd))
    app.add_handler(CommandHandler("addadmin",    add_admin_cmd))
    app.add_handler(CommandHandler("removeadmin", remove_admin_cmd))
    app.add_handler(CommandHandler("forcesub",    forcesub_cmd))
    app.add_handler(CommandHandler("batch",       batch_cmd))
    app.add_handler(CommandHandler("genlink",     genlink))

    app.add_handler(MessageHandler(
        filters.Document.ALL | filters.VIDEO | filters.AUDIO |
        filters.PHOTO | filters.VOICE | filters.VIDEO_NOTE |
        filters.Sticker.ALL | filters.ANIMATION,
        handle_file
    ))

    app.add_handler(CallbackQueryHandler(callback_handler))

    logger.info("🤖 Bot started! Render health server active.")
    app.run_polling(drop_pending_updates=True)

if __name__ == "__main__":
    main()
