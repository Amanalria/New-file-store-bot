"""
database.py — MongoDB database layer for File Storage Bot
"""

from datetime import datetime
from pymongo import MongoClient
from config import MONGO_URI, DB_NAME

# ── Connection ─────────────────────────────────────────────────────────────
_client = None
_db     = None

def get_db():
    global _client, _db
    if _db is None:
        _client = MongoClient(MONGO_URI)
        _db = _client[DB_NAME]
        _ensure_indexes()
    return _db

def _ensure_indexes():
    db = _db
    db.files.create_index("code", unique=True)
    db.batches.create_index("batch_code", unique=True)
    db.tokens.create_index("expires_at", expireAfterSeconds=0)   # TTL index auto-deletes expired tokens
    db.verify_codes.create_index("expires_at", expireAfterSeconds=0)  # TTL for verify codes too

def init_db():
    get_db()  # just connect & create indexes

# ══════════════════════════════════════════════════════════════════════════════
#  USERS
# ══════════════════════════════════════════════════════════════════════════════

def add_user(user_id: int, username: str, first_name: str):
    db = get_db()
    db.users.update_one(
        {"user_id": user_id},
        {"$setOnInsert": {
            "user_id": user_id,
            "username": username,
            "first_name": first_name,
            "is_admin": False,
            "is_banned": False,
            "joined_at": datetime.utcnow()
        }},
        upsert=True
    )

def count_users() -> int:
    return get_db().users.count_documents({})

def get_all_users() -> list:
    return [u["user_id"] for u in get_db().users.find({"is_banned": False}, {"user_id": 1})]

def is_banned(user_id: int) -> bool:
    doc = get_db().users.find_one({"user_id": user_id}, {"is_banned": 1})
    return bool(doc and doc.get("is_banned"))

def ban_user(user_id: int):
    get_db().users.update_one({"user_id": user_id}, {"$set": {"is_banned": True}}, upsert=True)

def unban_user(user_id: int):
    get_db().users.update_one({"user_id": user_id}, {"$set": {"is_banned": False}})

# ── Admins ──────────────────────────────────────────────────────────────────

def is_admin(user_id: int) -> bool:
    doc = get_db().users.find_one({"user_id": user_id}, {"is_admin": 1})
    return bool(doc and doc.get("is_admin"))

def add_admin(user_id: int):
    get_db().users.update_one(
        {"user_id": user_id},
        {"$set": {"is_admin": True}},
        upsert=True
    )

def remove_admin(user_id: int):
    get_db().users.update_one({"user_id": user_id}, {"$set": {"is_admin": False}})

# ══════════════════════════════════════════════════════════════════════════════
#  FILES
# ══════════════════════════════════════════════════════════════════════════════

def save_file(code, file_id, file_type, file_name, file_size, user_id, channel_msg_id):
    get_db().files.update_one(
        {"code": code},
        {"$set": {
            "file_id": file_id,
            "file_type": file_type,
            "file_name": file_name,
            "file_size": file_size,
            "user_id": user_id,
            "channel_msg_id": channel_msg_id,
            "created_at": datetime.utcnow()
        }},
        upsert=True
    )

def get_file(code) -> dict | None:
    return get_db().files.find_one({"code": code}, {"_id": 0})

def delete_file(code):
    get_db().files.delete_one({"code": code})

def count_files() -> int:
    return get_db().files.count_documents({})

def get_user_files(user_id: int) -> list:
    return list(get_db().files.find({"user_id": user_id}, {"_id": 0}))

# ══════════════════════════════════════════════════════════════════════════════
#  BATCHES
# ══════════════════════════════════════════════════════════════════════════════

def save_batch(batch_code: str, codes: list, user_id: int):
    get_db().batches.update_one(
        {"batch_code": batch_code},
        {"$set": {"codes": codes, "user_id": user_id, "created_at": datetime.utcnow()}},
        upsert=True
    )

def get_batch(batch_code: str) -> dict | None:
    return get_db().batches.find_one({"batch_code": batch_code}, {"_id": 0})

# ══════════════════════════════════════════════════════════════════════════════
#  TOKEN SYSTEM
# ══════════════════════════════════════════════════════════════════════════════

def set_user_token(user_id: int, token: str, expires_at: datetime):
    """Save/overwrite active token for user. TTL index auto-removes expired ones."""
    get_db().tokens.update_one(
        {"user_id": user_id},
        {"$set": {"token": token, "expires_at": expires_at}},
        upsert=True
    )

def get_user_token(user_id: int) -> dict | None:
    return get_db().tokens.find_one({"user_id": user_id}, {"_id": 0})

def token_is_valid(user_id: int) -> bool:
    doc = get_user_token(user_id)
    if not doc:
        return False
    return datetime.utcnow() < doc["expires_at"]

# ── Verify Codes (shortener redirect) ───────────────────────────────────────

def save_verify_code(code: str, user_id: int, expires_at: datetime):
    """One-time code embedded in the shortener destination URL."""
    get_db().verify_codes.update_one(
        {"code": code},
        {"$set": {"user_id": user_id, "expires_at": expires_at, "used": False}},
        upsert=True
    )

def pop_verify_code(code: str) -> int | None:
    """Returns user_id if code is valid & unused, then marks it used."""
    doc = get_db().verify_codes.find_one_and_update(
        {"code": code, "used": False, "expires_at": {"$gt": datetime.utcnow()}},
        {"$set": {"used": True}},
    )
    return doc["user_id"] if doc else None

# ══════════════════════════════════════════════════════════════════════════════
#  SETTINGS
# ══════════════════════════════════════════════════════════════════════════════

def get_setting(key: str, default=None):
    doc = get_db().settings.find_one({"key": key})
    if not doc:
        return default
    val = doc["value"]
    try:
        return int(val)
    except (ValueError, TypeError):
        return val

def set_setting(key: str, value):
    get_db().settings.update_one(
        {"key": key},
        {"$set": {"value": str(value)}},
        upsert=True
    )

# ══════════════════════════════════════════════════════════════════════════════
#  FORCE SUBSCRIBE
# ══════════════════════════════════════════════════════════════════════════════

def get_force_sub_channels() -> list:
    return [doc["channel_id"] for doc in get_db().force_sub.find({}, {"channel_id": 1})]

def add_force_sub(channel_id: int):
    get_db().force_sub.update_one(
        {"channel_id": channel_id},
        {"$set": {"channel_id": channel_id}},
        upsert=True
    )

def remove_force_sub(channel_id: int):
    get_db().force_sub.delete_one({"channel_id": channel_id})
