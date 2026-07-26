"""
Audit log repository — stores and queries all audit events.
"""

from __future__ import annotations

from typing import Optional
from motor.motor_asyncio import AsyncIOMotorDatabase

from bot.database.models import AuditLog
from bot.utils.logger import get_logger

log = get_logger(__name__)


class AuditRepository:
    def __init__(self, db: AsyncIOMotorDatabase) -> None:
        self._col = db["audit_logs"]

    async def insert(self, entry: AuditLog) -> None:
        await self._col.insert_one(entry.to_dict())

    async def get_by_ticket(self, guild_id: int, ticket_id: int, limit: int = 50) -> list[dict]:
        cursor = self._col.find(
            {"guild_id": guild_id, "ticket_id": ticket_id}
        ).sort("created_at", -1).limit(limit)
        return await cursor.to_list(length=limit)

    async def get_by_user(self, guild_id: int, user_id: int, limit: int = 50) -> list[dict]:
        cursor = self._col.find(
            {"guild_id": guild_id, "actor_id": user_id}
        ).sort("created_at", -1).limit(limit)
        return await cursor.to_list(length=limit)

    async def get_by_event_type(self, guild_id: int, event_type: str, limit: int = 50) -> list[dict]:
        cursor = self._col.find(
            {"guild_id": guild_id, "event_type": event_type}
        ).sort("created_at", -1).limit(limit)
        return await cursor.to_list(length=limit)

    async def get_recent(self, guild_id: int, limit: int = 50) -> list[dict]:
        cursor = self._col.find(
            {"guild_id": guild_id}
        ).sort("created_at", -1).limit(limit)
        return await cursor.to_list(length=limit)

    async def search(
        self,
        guild_id: int,
        ticket_id: Optional[int] = None,
        actor_id: Optional[int] = None,
        event_type: Optional[str] = None,
        limit: int = 50,
        skip: int = 0,
    ) -> list[dict]:
        query: dict = {"guild_id": guild_id}
        if ticket_id is not None:
            query["ticket_id"] = ticket_id
        if actor_id is not None:
            query["actor_id"] = actor_id
        if event_type is not None:
            query["event_type"] = event_type
        cursor = self._col.find(query).sort("created_at", -1).skip(skip).limit(limit)
        return await cursor.to_list(length=limit)
