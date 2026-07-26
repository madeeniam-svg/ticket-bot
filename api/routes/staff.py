"""
FastAPI routes for staff statistics and leaderboard.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends
from motor.motor_asyncio import AsyncIOMotorDatabase

from api.dependencies import get_db

router = APIRouter(prefix="/staff", tags=["Staff"])


@router.get("/{guild_id}/leaderboard")
async def leaderboard(
    guild_id: int,
    limit: int = 10,
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> list[dict]:
    pipeline = [
        {"$match": {"guild_id": guild_id}},
        {"$addFields": {
            "satisfaction_avg": {
                "$cond": [
                    {"$eq": ["$satisfaction_count", 0]},
                    0,
                    {"$divide": ["$satisfaction_total", "$satisfaction_count"]},
                ]
            }
        }},
        {"$sort": {"tickets_resolved": -1}},
        {"$limit": limit},
    ]
    cursor = db["staff_stats"].aggregate(pipeline)
    items = await cursor.to_list(length=limit)
    for item in items:
        item.pop("_id", None)
    return items


@router.get("/{guild_id}/{user_id}")
async def staff_stats(
    guild_id: int,
    user_id: int,
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> dict:
    from fastapi import HTTPException
    doc = await db["staff_stats"].find_one({"guild_id": guild_id, "user_id": user_id})
    if not doc:
        raise HTTPException(status_code=404, detail="Staff stats not found")
    doc.pop("_id", None)
    return doc
