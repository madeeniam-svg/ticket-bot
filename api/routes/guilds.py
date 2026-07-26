"""
FastAPI routes for guild configuration.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from motor.motor_asyncio import AsyncIOMotorDatabase

from api.dependencies import get_db

router = APIRouter(prefix="/guilds", tags=["Guilds"])


@router.get("/{guild_id}")
async def get_guild_config(
    guild_id: int,
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> dict:
    doc = await db["guilds"].find_one({"guild_id": guild_id})
    if not doc:
        raise HTTPException(status_code=404, detail="Guild not configured")
    doc.pop("_id", None)
    return doc


@router.get("/{guild_id}/audit")
async def get_audit_logs(
    guild_id: int,
    limit: int = 50,
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> list[dict]:
    cursor = db["audit_logs"].find({"guild_id": guild_id}).sort("created_at", -1).limit(limit)
    items = await cursor.to_list(length=limit)
    for item in items:
        item.pop("_id", None)
    return items
