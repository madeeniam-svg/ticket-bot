"""
Staff statistics repository.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional

from motor.motor_asyncio import AsyncIOMotorDatabase

from bot.database.models import StaffStats
from bot.utils.logger import get_logger

log = get_logger(__name__)


class StaffRepository:
    def __init__(self, db: AsyncIOMotorDatabase) -> None:
        self._col = db["staff_stats"]

    async def get(self, guild_id: int, user_id: int) -> Optional[StaffStats]:
        doc = await self._col.find_one({"guild_id": guild_id, "user_id": user_id})
        if doc is None:
            return None
        return StaffStats.from_dict(doc)

    async def get_dict(self, guild_id: int, user_id: int) -> Optional[dict]:
        return await self._col.find_one({"guild_id": guild_id, "user_id": user_id})

    async def get_or_create(self, guild_id: int, user_id: int, display_name: str = "") -> StaffStats:
        doc = await self.get_dict(guild_id, user_id)
        if doc:
            return StaffStats.from_dict(doc)
        stats = StaffStats(guild_id=guild_id, user_id=user_id, display_name=display_name)
        await self.upsert(stats)
        return stats

    async def upsert(self, stats: StaffStats) -> None:
        stats.updated_at = datetime.now(tz=timezone.utc)
        d = stats.to_dict()
        await self._col.update_one(
            {"guild_id": stats.guild_id, "user_id": stats.user_id},
            {"$set": d},
            upsert=True,
        )

    async def increment(self, guild_id: int, user_id: int, field: str, amount: float = 1) -> None:
        now = datetime.now(tz=timezone.utc)
        await self._col.update_one(
            {"guild_id": guild_id, "user_id": user_id},
            {"$inc": {field: amount}, "$set": {"updated_at": now}},
            upsert=True,
        )

    async def add_satisfaction(self, guild_id: int, user_id: int, rating: int) -> None:
        now = datetime.now(tz=timezone.utc)
        await self._col.update_one(
            {"guild_id": guild_id, "user_id": user_id},
            {
                "$inc": {"satisfaction_total": rating, "satisfaction_count": 1},
                "$set": {"updated_at": now},
            },
            upsert=True,
        )

    async def add_first_response(self, guild_id: int, user_id: int, minutes: float) -> None:
        now = datetime.now(tz=timezone.utc)
        await self._col.update_one(
            {"guild_id": guild_id, "user_id": user_id},
            {
                "$inc": {"total_first_response_minutes": minutes, "first_response_count": 1},
                "$set": {"updated_at": now},
            },
            upsert=True,
        )

    async def add_resolution(self, guild_id: int, user_id: int, minutes: float) -> None:
        now = datetime.now(tz=timezone.utc)
        await self._col.update_one(
            {"guild_id": guild_id, "user_id": user_id},
            {
                "$inc": {"total_resolution_minutes": minutes, "resolution_count": 1},
                "$set": {"updated_at": now},
            },
            upsert=True,
        )

    async def get_leaderboard(self, guild_id: int, limit: int = 10) -> list[dict]:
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
            {"$sort": {"tickets_resolved": -1, "satisfaction_avg": -1}},
            {"$limit": limit},
        ]
        cursor = self._col.aggregate(pipeline)
        return await cursor.to_list(length=limit)

    async def get_all(self, guild_id: int) -> list[dict]:
        cursor = self._col.find({"guild_id": guild_id})
        return await cursor.to_list(length=500)
