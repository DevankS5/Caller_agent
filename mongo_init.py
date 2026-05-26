"""
OutboundAI — MongoDB Initialization Script
Run once: python mongo_init.py
Safe to re-run — all operations are idempotent.
"""
import asyncio
import os
from dotenv import load_dotenv

load_dotenv(".env")

async def init():
    from motor.motor_asyncio import AsyncIOMotorClient
    uri = os.getenv("MONGODB_URI", "mongodb://localhost:27017")
    db_name = os.getenv("MONGODB_DB", "outboundai")
    client = AsyncIOMotorClient(uri)
    db = client[db_name]

    # ── appointments ──────────────────────────────────────────────────────────
    # { _id: str, name, phone, date, time, service, status, created_at, calcom_booking_uid }
    await db.create_collection("appointments", check_exists=False)
    await db["appointments"].create_index("phone")
    await db["appointments"].create_index([("date", 1), ("time", 1)])
    await db["appointments"].create_index("status")
    print("✅ appointments collection ready")

    # ── call_logs ─────────────────────────────────────────────────────────────
    # { _id: str, phone_number, lead_name, outcome, reason, duration_seconds,
    #   timestamp, recording_url, notes }
    await db.create_collection("call_logs", check_exists=False)
    await db["call_logs"].create_index("phone_number")
    await db["call_logs"].create_index([("timestamp", -1)])
    await db["call_logs"].create_index("outcome")
    print("✅ call_logs collection ready")

    # ── settings ──────────────────────────────────────────────────────────────
    # { _id: str (key), value: str, updated_at: str }
    await db.create_collection("settings", check_exists=False)
    # _id index is auto-created by MongoDB — no manual index needed
    print("✅ settings collection ready")

    # ── error_logs ────────────────────────────────────────────────────────────
    # { _id: str, source, level, message, detail, timestamp }
    await db.create_collection("error_logs", check_exists=False)
    await db["error_logs"].create_index([("timestamp", -1)])
    await db["error_logs"].create_index("level")
    await db["error_logs"].create_index("source")
    print("✅ error_logs collection ready")

    # ── campaigns ─────────────────────────────────────────────────────────────
    # { _id: str, name, status, contacts_json, schedule_type, schedule_time,
    #   call_delay_seconds, system_prompt, created_at, last_run_at,
    #   total_dispatched, total_failed, agent_profile_id }
    await db.create_collection("campaigns", check_exists=False)
    await db["campaigns"].create_index([("created_at", -1)])
    await db["campaigns"].create_index("status")
    print("✅ campaigns collection ready")

    # ── contact_memory ────────────────────────────────────────────────────────
    # { _id: str, phone_number, insight, created_at }
    await db.create_collection("contact_memory", check_exists=False)
    await db["contact_memory"].create_index("phone_number")
    await db["contact_memory"].create_index([("created_at", -1)])
    print("✅ contact_memory collection ready")

    # ── agent_profiles ────────────────────────────────────────────────────────
    # { _id: str, name, voice, model, system_prompt, enabled_tools,
    #   is_default: bool, created_at }
    await db.create_collection("agent_profiles", check_exists=False)
    await db["agent_profiles"].create_index([("created_at", 1)])
    await db["agent_profiles"].create_index("is_default")
    print("✅ agent_profiles collection ready")

    client.close()
    print("\n🎉 MongoDB initialization complete.")


if __name__ == "__main__":
    asyncio.run(init())
