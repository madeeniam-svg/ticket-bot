"""
Ticket repository — all database operations for ticket documents.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional

from motor.motor_asyncio import AsyncIOMotorDatabase

from bot.database.models import Ticket
from bot.utils.logger import get_logger

log = get_logger(__name__)


class TicketRepository:
    def __init__(self, db: AsyncIOMotorDatabase) -> None:
        self._col = db["tickets"]

    # ── Create ────────────────────────────────────────────────────────────────

    async def create(self, ticket: Ticket) -> None:
        await self._col.insert_one(ticket.to_dict())

    # ── Read ──────────────────────────────────────────────────────────────────

    async def get_by_channel(self, channel_id: int) -> Optional[dict]:
        return await self._col.find_one({"channel_id": channel_id})

    async def get_by_ticket_id(self, guild_id: int, ticket_id: int) -> Optional[dict]:
        return await self._col.find_one({"guild_id": guild_id, "ticket_id": ticket_id})

    async def get_open_by_creator(self, guild_id: int, creator_id: int) -> list[dict]:
        cursor = self._col.find({
            "guild_id": guild_id,
            "creator_id": creator_id,
            "status": {"$in": ["open", "claimed", "escalated"]},
        })
        return await cursor.to_list(length=20)

    async def get_unclaimed(self, guild_id: int) -> list[dict]:
        cursor = self._col.find({"guild_id": guild_id, "status": "open"})
        return await cursor.to_list(length=500)

    async def get_claimed_by(self, guild_id: int, user_id: int) -> list[dict]:
        cursor = self._col.find({
            "guild_id": guild_id,
            "claimer_id": user_id,
            "status": {"$in": ["claimed", "escalated"]},
        })
        return await cursor.to_list(length=100)

    async def get_open_tickets(self, guild_id: int) -> list[dict]:
        cursor = self._col.find({
            "guild_id": guild_id,
            "status": {"$in": ["open", "claimed", "escalated"]},
        })
        return await cursor.to_list(length=1000)

    async def get_all(self, guild_id: int, limit: int = 100, skip: int = 0) -> list[dict]:
        cursor = self._col.find({"guild_id": guild_id}).sort("created_at", -1).skip(skip).limit(limit)
        return await cursor.to_list(length=limit)

    async def count_open(self, guild_id: int) -> int:
        return await self._col.count_documents({
            "guild_id": guild_id,
            "status": {"$in": ["open", "claimed", "escalated"]},
        })

    # ── Update ────────────────────────────────────────────────────────────────

    async def update(self, channel_id: int, update: dict) -> None:
        update.setdefault("updated_at", datetime.now(tz=timezone.utc))
        await self._col.update_one({"channel_id": channel_id}, {"$set": update})

    async def claim(self, channel_id: int, claimer_id: int) -> None:
        now = datetime.now(tz=timezone.utc)
        await self._col.update_one(
            {"channel_id": channel_id},
            {"$set": {
                "claimer_id": claimer_id,
                "claimed_at": now,
                "status": "claimed",
                "updated_at": now,
            }},
        )

    async def unclaim(self, channel_id: int) -> None:
        now = datetime.now(tz=timezone.utc)
        await self._col.update_one(
            {"channel_id": channel_id},
            {"$set": {
                "claimer_id": None,
                "claimed_at": None,
                "status": "open",
                "updated_at": now,
            }},
        )

    async def close(self, channel_id: int, closed_by: int) -> None:
        now = datetime.now(tz=timezone.utc)
        await self._col.update_one(
            {"channel_id": channel_id},
            {"$set": {
                "status": "closed",
                "closed_at": now,
                "closed_by": closed_by,
                "updated_at": now,
            }},
        )

    async def delete(self, channel_id: int) -> None:
        now = datetime.now(tz=timezone.utc)
        await self._col.update_one(
            {"channel_id": channel_id},
            {"$set": {"status": "deleted", "updated_at": now}},
        )

    async def set_priority(self, channel_id: int, priority: str) -> None:
        await self.update(channel_id, {"priority": priority})

    async def set_status(self, channel_id: int, status: str) -> None:
        await self.update(channel_id, {"status": status})

    async def set_transcript(self, channel_id: int, path: str) -> None:
        await self.update(channel_id, {"transcript_path": path})

    async def set_channel_id(self, guild_id: int, ticket_id: int, channel_id: int) -> None:
        await self._col.update_one(
            {"guild_id": guild_id, "ticket_id": ticket_id},
            {"$set": {"channel_id": channel_id, "updated_at": datetime.now(tz=timezone.utc)}},
        )

    async def set_escalated(self, channel_id: int, escalated: bool) -> None:
        now = datetime.now(tz=timezone.utc)
        update = {"escalated": escalated, "updated_at": now}
        if escalated:
            update["escalated_at"] = now
            update["status"] = "escalated"
        else:
            update["status"] = "claimed"
        await self._col.update_one({"channel_id": channel_id}, {"$set": update})

    async def set_transfer_pending(
        self, channel_id: int, pending: bool, from_id: Optional[int] = None
    ) -> None:
        await self.update(channel_id, {
            "transfer_pending": pending,
            "transfer_from_id": from_id if pending else None,
        })

    async def add_user(self, channel_id: int, user_id: int) -> None:
        await self._col.update_one(
            {"channel_id": channel_id},
            {"$addToSet": {"users_added": user_id}},
        )

    async def remove_user(self, channel_id: int, user_id: int) -> None:
        await self._col.update_one(
            {"channel_id": channel_id},
            {"$pull": {"users_added": user_id}},
        )

    async def add_note(self, channel_id: int, note: dict) -> None:
        await self._col.update_one(
            {"channel_id": channel_id},
            {"$push": {"notes": note}},
        )

    async def set_last_staff_message(self, channel_id: int, dt: datetime) -> None:
        await self._col.update_one(
            {"channel_id": channel_id},
            {"$set": {"last_staff_message_at": dt}},
        )

    async def increment_reminder_count(self, channel_id: int) -> None:
        await self._col.update_one(
            {"channel_id": channel_id},
            {"$inc": {"reminder_count": 1}},
        )
