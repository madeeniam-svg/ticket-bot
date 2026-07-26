"""
Database connection management for MongoDB (Motor) and Redis (aioredis).
Provides async context managers and lazy initialisation.
"""

from __future__ import annotations

import asyncio
from typing import Optional

import motor.motor_asyncio
import redis.asyncio as aioredis
from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase

from bot.config import get_config
from bot.utils.logger import get_logger

log = get_logger(__name__)

# ── Singletons ─────────────────────────────────────────────────────────────────

_mongo_client: Optional[AsyncIOMotorClient] = None
_redis_client: Optional[aioredis.Redis] = None


async def init_mongo() -> AsyncIOMotorDatabase:
    """Initialise and return the MongoDB database handle."""
    global _mongo_client
    cfg = get_config()
    if _mongo_client is None:
        log.info("Connecting to MongoDB", uri=cfg.MONGODB_URI, db=cfg.MONGODB_DB)
        _mongo_client = motor.motor_asyncio.AsyncIOMotorClient(
            cfg.MONGODB_URI,
            serverSelectionTimeoutMS=5000,
        )
        # Verify connection
        await _mongo_client.admin.command("ping")
        log.info("MongoDB connected successfully")
    return _mongo_client[cfg.MONGODB_DB]


async def init_redis() -> aioredis.Redis:
    """Initialise and return the Redis connection."""
    global _redis_client
    cfg = get_config()
    if _redis_client is None:
        log.info("Connecting to Redis", url=cfg.REDIS_URL)
        _redis_client = aioredis.from_url(
            cfg.REDIS_URL,
            encoding="utf-8",
            decode_responses=True,
            socket_connect_timeout=5,
        )
        await _redis_client.ping()
        log.info("Redis connected successfully")
    return _redis_client


async def close_connections() -> None:
    """Close all database connections gracefully."""
    global _mongo_client, _redis_client
    if _mongo_client:
        _mongo_client.close()
        _mongo_client = None
        log.info("MongoDB connection closed")
    if _redis_client:
        await _redis_client.aclose()
        _redis_client = None
        log.info("Redis connection closed")


async def ensure_indexes(db: AsyncIOMotorDatabase) -> None:
    """
    Create all required database indexes.
    Safe to call multiple times — uses createIndex idempotency.
    """
    log.info("Ensuring database indexes")

    # Guilds
    await db["guilds"].create_index("guild_id", unique=True)

    # Tickets
    await db["tickets"].create_index("guild_id")
    await db["tickets"].create_index("creator_id")
    await db["tickets"].create_index("claimer_id")
    await db["tickets"].create_index("status")
    await db["tickets"].create_index("channel_id", unique=True, sparse=True)
    await db["tickets"].create_index([("guild_id", 1), ("ticket_id", 1)], unique=True)
    await db["tickets"].create_index("created_at")

    # Staff stats
    await db["staff_stats"].create_index([("guild_id", 1), ("user_id", 1)], unique=True)

    # Audit logs
    await db["audit_logs"].create_index("guild_id")
    await db["audit_logs"].create_index("ticket_id")
    await db["audit_logs"].create_index("actor_id")
    await db["audit_logs"].create_index("event_type")
    await db["audit_logs"].create_index("created_at")

    # Satisfaction surveys
    await db["satisfaction"].create_index("ticket_id", unique=True)
    await db["satisfaction"].create_index("guild_id")
    await db["satisfaction"].create_index("staff_id")

    # Counters (for auto-incrementing ticket IDs)
    await db["counters"].create_index("name", unique=True)

    log.info("Database indexes ensured")


async def get_next_ticket_id(db: AsyncIOMotorDatabase, guild_id: int) -> int:
    """
    Atomically increment and return the next ticket ID for a guild.
    Uses MongoDB findOneAndUpdate for atomic increment.
    """
    result = await db["counters"].find_one_and_update(
        {"name": f"ticket_id_{guild_id}"},
        {"$inc": {"seq": 1}},
        upsert=True,
        return_document=True,
    )
    return result["seq"]
