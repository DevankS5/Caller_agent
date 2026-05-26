import os
import uuid
from datetime import datetime, timedelta
from typing import Optional
from collections import defaultdict

# ---------------------------------------------------------------------------
# DEFAULTS — all loaded from environment variables only.
# Never hardcode real credentials here. Use Coolify env vars or .env file.
# ---------------------------------------------------------------------------
DEFAULTS = {
    "LIVEKIT_URL":             os.getenv("LIVEKIT_URL", ""),
    "LIVEKIT_API_KEY":         os.getenv("LIVEKIT_API_KEY", ""),
    "LIVEKIT_API_SECRET":      os.getenv("LIVEKIT_API_SECRET", ""),
    "GOOGLE_API_KEY":          os.getenv("GOOGLE_API_KEY", ""),
    "GEMINI_MODEL":            os.getenv("GEMINI_MODEL", "gemini-3.1-flash-live-preview"),
    "GEMINI_TTS_VOICE":        os.getenv("GEMINI_TTS_VOICE", "Aoede"),
    "USE_GEMINI_REALTIME":     os.getenv("USE_GEMINI_REALTIME", "true"),
    "TWILIO_ACCOUNT_SID":      os.getenv("TWILIO_ACCOUNT_SID", ""),
    "TWILIO_AUTH_TOKEN":       os.getenv("TWILIO_AUTH_TOKEN", ""),
    "TWILIO_FROM_NUMBER":      os.getenv("TWILIO_FROM_NUMBER", ""),
    "TWILIO_SIP_DOMAIN":       os.getenv("TWILIO_SIP_DOMAIN", ""),
    "OUTBOUND_TRUNK_ID":       os.getenv("OUTBOUND_TRUNK_ID", ""),
    "DEFAULT_TRANSFER_NUMBER": os.getenv("DEFAULT_TRANSFER_NUMBER", ""),
    "MONGODB_URI":             os.getenv("MONGODB_URI", "mongodb://localhost:27017"),
    "MONGODB_DB":              os.getenv("MONGODB_DB", "outboundai"),
    "DEEPGRAM_API_KEY":        os.getenv("DEEPGRAM_API_KEY", ""),
}


def _default(key: str) -> str:
    return os.getenv(key, DEFAULTS.get(key, ""))


SENSITIVE_KEYS = {
    "LIVEKIT_API_KEY", "LIVEKIT_API_SECRET", "GOOGLE_API_KEY",
    "TWILIO_AUTH_TOKEN", "CALCOM_API_KEY",
    "AWS_SECRET_ACCESS_KEY", "S3_SECRET_ACCESS_KEY",
    "DEEPGRAM_API_KEY", "MONGODB_URI",
}


def _get_db():
    """Return MongoDB database handle (sync-compatible Motor client)."""
    from motor.motor_asyncio import AsyncIOMotorClient
    uri = _default("MONGODB_URI")
    db_name = _default("MONGODB_DB")
    client = AsyncIOMotorClient(uri)
    return client[db_name]


# Singleton motor client to avoid creating a new connection per call
_motor_client = None
_motor_db = None

def _db():
    global _motor_client, _motor_db
    if _motor_db is None:
        from motor.motor_asyncio import AsyncIOMotorClient
        uri = _default("MONGODB_URI")
        db_name = _default("MONGODB_DB")
        _motor_client = AsyncIOMotorClient(uri)
        _motor_db = _motor_client[db_name]
    return _motor_db


def init_db() -> None:
    uri = os.getenv("MONGODB_URI", DEFAULTS["MONGODB_URI"])
    db_name = os.getenv("MONGODB_DB", DEFAULTS["MONGODB_DB"])
    if not uri:
        print("[WARN] MONGODB_URI not set.")
        return
    try:
        from pymongo import MongoClient
        client = MongoClient(uri, serverSelectionTimeoutMS=5000)
        client[db_name].list_collection_names()
        client.close()
        print("[OK] MongoDB connected")
    except Exception as exc:
        print(f"[WARN] MongoDB connection failed: {exc}")
        print("   Check MONGODB_URI and run mongo_init.py")


# ── Settings ─────────────────────────────────────────────────────────────────

async def get_all_settings() -> dict:
    db = _db()
    cursor = db["settings"].find({})
    rows = await cursor.to_list(length=1000)
    KNOWN_KEYS = [
        "LIVEKIT_URL", "LIVEKIT_API_KEY", "LIVEKIT_API_SECRET",
        "GOOGLE_API_KEY", "GEMINI_MODEL", "GEMINI_TTS_VOICE", "USE_GEMINI_REALTIME",
        "TWILIO_ACCOUNT_SID", "TWILIO_AUTH_TOKEN", "TWILIO_FROM_NUMBER",
        "TWILIO_SIP_DOMAIN", "OUTBOUND_TRUNK_ID", "DEFAULT_TRANSFER_NUMBER",
        "DEEPGRAM_API_KEY",
        "MONGODB_URI", "MONGODB_DB",
        "S3_ACCESS_KEY_ID", "S3_SECRET_ACCESS_KEY", "S3_ENDPOINT_URL", "S3_REGION", "S3_BUCKET",
        "CALCOM_API_KEY", "CALCOM_EVENT_TYPE_ID", "CALCOM_TIMEZONE",
        "ENABLED_TOOLS",
    ]
    out: dict = {}
    for k in KNOWN_KEYS:
        env_val = _default(k)
        if k in SENSITIVE_KEYS:
            out[k] = {"value": "", "configured": bool(env_val)}
        else:
            out[k] = {"value": env_val, "configured": bool(env_val)}
    for row in rows:
        k = row["_id"]
        v = row.get("value", "")
        if k == "TEST_KEY":
            continue
        if k in SENSITIVE_KEYS:
            out[k] = {"value": "", "configured": bool(v)}
        else:
            out[k] = {"value": v, "configured": bool(v)}
    return out


async def save_settings(data: dict) -> None:
    db = _db()
    updated_at = datetime.now().isoformat()
    for k, v in data.items():
        if v is not None and v != "":
            await db["settings"].update_one(
                {"_id": k},
                {"$set": {"value": str(v), "updated_at": updated_at}},
                upsert=True,
            )


async def get_setting(key: str, default: str = "") -> str:
    db = _db()
    doc = await db["settings"].find_one({"_id": key})
    if doc:
        return doc.get("value", "")
    return _default(key) or default


async def set_setting(key: str, value: str) -> None:
    db = _db()
    await db["settings"].update_one(
        {"_id": key},
        {"$set": {"value": value, "updated_at": datetime.now().isoformat()}},
        upsert=True,
    )


async def get_enabled_tools() -> list:
    raw = await get_setting("ENABLED_TOOLS", "")
    if not raw:
        return []
    try:
        import json
        result = json.loads(raw)
        return result if isinstance(result, list) else []
    except Exception:
        return []


# ── Error logs ────────────────────────────────────────────────────────────────

async def log_error(source: str, message: str, detail: str = "", level: str = "error") -> None:
    try:
        db = _db()
        await db["error_logs"].insert_one({
            "_id": str(uuid.uuid4()),
            "source": source,
            "level": level,
            "message": message[:500],
            "detail": detail[:2000],
            "timestamp": datetime.now().isoformat(),
        })
    except Exception:
        pass


async def get_errors(limit: int = 100) -> list:
    db = _db()
    cursor = db["error_logs"].find({}, {"_id": 0, "id": "$_id"}).sort("timestamp", -1).limit(limit)
    docs = await cursor.to_list(length=limit)
    # normalize _id → id for API consistency
    return [_norm(d) for d in docs]


async def get_logs(level: Optional[str] = None, source: Optional[str] = None, limit: int = 200) -> list:
    db = _db()
    query: dict = {}
    if level:
        query["level"] = level
    if source:
        query["source"] = source
    cursor = db["error_logs"].find(query).sort("timestamp", -1).limit(limit)
    docs = await cursor.to_list(length=limit)
    return [_norm(d) for d in docs]


async def clear_errors() -> None:
    db = _db()
    await db["error_logs"].delete_many({})


# ── Appointments ──────────────────────────────────────────────────────────────

def _norm(doc: dict) -> dict:
    """Rename MongoDB _id → id for API responses."""
    if doc and "_id" in doc:
        doc["id"] = doc.pop("_id")
    return doc


async def insert_appointment(name: str, phone: str, date: str, time: str, service: str) -> str:
    full_id = str(uuid.uuid4())
    booking_id = full_id[:8].upper()
    db = _db()
    await db["appointments"].insert_one({
        "_id": full_id,
        "name": name, "phone": phone,
        "date": date, "time": time, "service": service,
        "status": "booked",
        "created_at": datetime.now().isoformat(),
        "calcom_booking_uid": None,
    })
    return booking_id


async def check_slot(date: str, time: str) -> bool:
    """Returns True if slot is available (no existing booking)."""
    db = _db()
    doc = await db["appointments"].find_one({"date": date, "time": time, "status": "booked"})
    return doc is None


async def get_next_available(date: str, time: str) -> str:
    try:
        dt = datetime.strptime(f"{date} {time}", "%Y-%m-%d %H:%M")
    except ValueError:
        dt = datetime.now().replace(minute=0, second=0, microsecond=0) + timedelta(hours=1)
    for _ in range(7 * 24):
        dt += timedelta(hours=1)
        if 9 <= dt.hour < 18:
            if await check_slot(dt.strftime("%Y-%m-%d"), dt.strftime("%H:%M")):
                return f"{dt.strftime('%Y-%m-%d')} at {dt.strftime('%H:%M')}"
    return "no open slots found in the next 7 days"


async def get_all_appointments(date_filter: Optional[str] = None) -> list:
    db = _db()
    query: dict = {}
    if date_filter:
        query["date"] = date_filter
    cursor = db["appointments"].find(query).sort([("date", 1), ("time", 1)])
    docs = await cursor.to_list(length=10000)
    return [_norm(d) for d in docs]


async def cancel_appointment(appointment_id: str) -> bool:
    db = _db()
    result = await db["appointments"].update_one(
        {"_id": appointment_id, "status": "booked"},
        {"$set": {"status": "cancelled"}},
    )
    return result.modified_count > 0


async def get_appointments_by_phone(phone: str) -> list:
    db = _db()
    cursor = db["appointments"].find({"phone": phone}).sort("date", -1)
    docs = await cursor.to_list(length=1000)
    return [_norm(d) for d in docs]


# ── Call logs ─────────────────────────────────────────────────────────────────

async def log_call(
    phone_number: str, lead_name: Optional[str], outcome: str, reason: str,
    duration_seconds: int, recording_url: Optional[str] = None, notes: Optional[str] = None,
) -> None:
    db = _db()
    row: dict = {
        "_id": str(uuid.uuid4()),
        "phone_number": phone_number,
        "lead_name": lead_name,
        "outcome": outcome,
        "reason": reason,
        "duration_seconds": duration_seconds,
        "timestamp": datetime.now().isoformat(),
        "recording_url": recording_url,
        "notes": notes,
    }
    await db["call_logs"].insert_one(row)


async def get_all_calls(page: int = 1, limit: int = 20) -> list:
    db = _db()
    skip = (page - 1) * limit
    cursor = db["call_logs"].find({}).sort("timestamp", -1).skip(skip).limit(limit)
    docs = await cursor.to_list(length=limit)
    return [_norm(d) for d in docs]


async def get_calls_by_phone(phone: str) -> list:
    db = _db()
    cursor = db["call_logs"].find({"phone_number": phone}).sort("timestamp", -1)
    docs = await cursor.to_list(length=1000)
    return [_norm(d) for d in docs]


async def update_call_notes(call_id: str, notes: str) -> bool:
    db = _db()
    result = await db["call_logs"].update_one({"_id": call_id}, {"$set": {"notes": notes}})
    return result.modified_count > 0


async def get_contacts() -> list:
    db = _db()
    cursor = db["call_logs"].find({}).sort("timestamp", -1)
    rows = await cursor.to_list(length=100000)
    contacts: dict = {}
    for row in rows:
        phone = row["phone_number"]
        if phone not in contacts:
            contacts[phone] = {
                "phone_number": phone,
                "lead_name": row.get("lead_name"),
                "total_calls": 0,
                "booked": 0,
                "last_call": row["timestamp"],
                "last_outcome": row.get("outcome"),
            }
        contacts[phone]["total_calls"] += 1
        if row.get("outcome") == "booked":
            contacts[phone]["booked"] += 1
    return sorted(contacts.values(), key=lambda c: c["last_call"], reverse=True)


# ── Stats ─────────────────────────────────────────────────────────────────────

async def get_stats() -> dict:
    db = _db()
    cursor = db["call_logs"].find({}, {"outcome": 1, "duration_seconds": 1, "timestamp": 1})
    rows = await cursor.to_list(length=100000)
    total_calls    = len(rows)
    booked         = sum(1 for r in rows if r.get("outcome") == "booked")
    not_interested = sum(1 for r in rows if r.get("outcome") == "not_interested")
    durations      = [r["duration_seconds"] for r in rows if r.get("duration_seconds")]
    avg_dur        = sum(durations) / len(durations) if durations else 0
    booking_rate   = round((booked / total_calls * 100) if total_calls else 0, 1)
    outcomes: dict = {}
    for r in rows:
        o = r.get("outcome") or "unknown"
        outcomes[o] = outcomes.get(o, 0) + 1
    daily: dict = defaultdict(int)
    for r in rows:
        ts = (r.get("timestamp") or "")[:10]
        if ts:
            daily[ts] += 1
    today = datetime.now().date()
    timeline = [
        {"date": (today - timedelta(days=i)).isoformat(), "count": daily.get((today - timedelta(days=i)).isoformat(), 0)}
        for i in range(13, -1, -1)
    ]
    dur_sum: dict = defaultdict(float)
    dur_cnt: dict = defaultdict(int)
    for r in rows:
        o = r.get("outcome") or "unknown"
        sec = r.get("duration_seconds")
        if sec:
            dur_sum[o] += sec
            dur_cnt[o] += 1
    duration_by_outcome = {o: dur_sum[o] / dur_cnt[o] for o in dur_sum}
    return {
        "total_calls": total_calls, "booked": booked, "not_interested": not_interested,
        "avg_duration_seconds": round(avg_dur, 1), "booking_rate_percent": booking_rate,
        "outcomes": outcomes, "timeline": timeline, "duration_by_outcome": duration_by_outcome,
    }


# ── Campaigns ─────────────────────────────────────────────────────────────────

async def create_campaign(
    name: str, contacts_json: str, schedule_type: str = "once",
    schedule_time: str = "09:00", call_delay_seconds: int = 3,
    system_prompt: Optional[str] = None, agent_profile_id: Optional[str] = None,
) -> str:
    campaign_id = str(uuid.uuid4())
    db = _db()
    row: dict = {
        "_id": campaign_id,
        "name": name, "status": "active",
        "contacts_json": contacts_json,
        "schedule_type": schedule_type,
        "schedule_time": schedule_time,
        "call_delay_seconds": call_delay_seconds,
        "created_at": datetime.now().isoformat(),
        "last_run_at": None,
        "total_dispatched": 0,
        "total_failed": 0,
        "system_prompt": system_prompt,
        "agent_profile_id": agent_profile_id,
    }
    await db["campaigns"].insert_one(row)
    return campaign_id


async def get_all_campaigns() -> list:
    db = _db()
    cursor = db["campaigns"].find({}).sort("created_at", -1)
    docs = await cursor.to_list(length=10000)
    return [_norm(d) for d in docs]


async def get_campaign(campaign_id: str) -> Optional[dict]:
    db = _db()
    doc = await db["campaigns"].find_one({"_id": campaign_id})
    return _norm(doc) if doc else None


async def update_campaign_status(campaign_id: str, status: str) -> bool:
    db = _db()
    result = await db["campaigns"].update_one({"_id": campaign_id}, {"$set": {"status": status}})
    return result.modified_count > 0


async def update_campaign_run_stats(campaign_id: str, dispatched: int, failed: int) -> None:
    db = _db()
    await db["campaigns"].update_one(
        {"_id": campaign_id},
        {"$set": {
            "last_run_at": datetime.now().isoformat(),
            "total_dispatched": dispatched,
            "total_failed": failed,
            "status": "completed",
        }},
    )


async def delete_campaign(campaign_id: str) -> bool:
    db = _db()
    result = await db["campaigns"].delete_one({"_id": campaign_id})
    return result.deleted_count > 0


# ── Contact Memory ────────────────────────────────────────────────────────────

async def add_contact_memory(phone: str, insight: str) -> None:
    db = _db()
    await db["contact_memory"].insert_one({
        "_id": str(uuid.uuid4()),
        "phone_number": phone,
        "insight": insight[:1000],
        "created_at": datetime.now().isoformat(),
    })


async def get_contact_memory(phone: str) -> list:
    db = _db()
    cursor = db["contact_memory"].find({"phone_number": phone}, {"_id": 0, "insight": 1, "created_at": 1}).sort("created_at", -1).limit(20)
    return await cursor.to_list(length=20)


async def compress_contact_memory(phone: str, compressed: str) -> None:
    db = _db()
    await db["contact_memory"].delete_many({"phone_number": phone})
    await db["contact_memory"].insert_one({
        "_id": str(uuid.uuid4()),
        "phone_number": phone,
        "insight": compressed[:2000],
        "created_at": datetime.now().isoformat(),
    })


# ── Agent Profiles ────────────────────────────────────────────────────────────

async def get_all_agent_profiles() -> list:
    db = _db()
    cursor = db["agent_profiles"].find({}).sort("created_at", 1)
    docs = await cursor.to_list(length=10000)
    return [_norm(d) for d in docs]


async def get_agent_profile(profile_id: str) -> Optional[dict]:
    db = _db()
    doc = await db["agent_profiles"].find_one({"_id": profile_id})
    return _norm(doc) if doc else None


async def create_agent_profile(
    name: str, voice: str = "Aoede", model: str = "gemini-3.1-flash-live-preview",
    system_prompt: Optional[str] = None, enabled_tools: str = "[]", is_default: bool = False,
) -> str:
    profile_id = str(uuid.uuid4())
    db = _db()
    if is_default:
        await db["agent_profiles"].update_many({}, {"$set": {"is_default": False}})
    await db["agent_profiles"].insert_one({
        "_id": profile_id,
        "name": name, "voice": voice, "model": model,
        "system_prompt": system_prompt,
        "enabled_tools": enabled_tools,
        "is_default": is_default,
        "created_at": datetime.now().isoformat(),
    })
    return profile_id


async def update_agent_profile(profile_id: str, updates: dict) -> bool:
    db = _db()
    result = await db["agent_profiles"].update_one({"_id": profile_id}, {"$set": updates})
    return result.modified_count > 0


async def delete_agent_profile(profile_id: str) -> bool:
    db = _db()
    result = await db["agent_profiles"].delete_one({"_id": profile_id})
    return result.deleted_count > 0


async def set_default_agent_profile(profile_id: str) -> None:
    db = _db()
    await db["agent_profiles"].update_many({}, {"$set": {"is_default": False}})
    await db["agent_profiles"].update_one({"_id": profile_id}, {"$set": {"is_default": True}})
