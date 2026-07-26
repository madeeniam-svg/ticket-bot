"""
Staff management service — tracks statistics and performance metrics.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional

import discord
from motor.motor_asyncio import AsyncIOMotorDatabase

from bot.database.repositories.staff_repo import StaffRepository
from bot.database.models import StaffStats
from bot.utils.logger import get_logger

log = get_logger(__name__)


class StaffService:
    def __init__(self, db: AsyncIOMotorDatabase) -> None:
        self._repo = StaffRepository(db)

    async def get_stats(self, guild_id: int, user_id: int) -> Optional[StaffStats]:
        return await self._repo.get(guild_id, user_id)

    async def ensure_stats(
        self, guild_id: int, user_id: int, display_name: str = ""
    ) -> StaffStats:
        return await self._repo.get_or_create(guild_id, user_id, display_name)

    async def on_ticket_claimed(
        self,
        guild_id: int,
        claimer: discord.Member,
        ticket_created_at: datetime,
    ) -> None:
        """Update stats when a staff member claims a ticket."""
        now = datetime.now(tz=timezone.utc)
        first_response_minutes = (now - ticket_created_at).total_seconds() / 60

        await self._repo.get_or_create(guild_id, claimer.id, claimer.display_name)
        await self._repo.increment(guild_id, claimer.id, "tickets_claimed")
        await self._repo.increment(guild_id, claimer.id, "active_tickets")
        await self._repo.add_first_response(guild_id, claimer.id, first_response_minutes)

    async def on_ticket_resolved(
        self,
        guild_id: int,
        claimer_id: int,
        ticket_created_at: datetime,
    ) -> None:
        """Update stats when a ticket is resolved/closed."""
        now = datetime.now(tz=timezone.utc)
        resolution_minutes = (now - ticket_created_at).total_seconds() / 60

        await self._repo.increment(guild_id, claimer_id, "tickets_resolved")
        await self._repo.increment(guild_id, claimer_id, "active_tickets", -1)
        await self._repo.add_resolution(guild_id, claimer_id, resolution_minutes)

    async def on_transfer_initiated(self, guild_id: int, user_id: int) -> None:
        await self._repo.increment(guild_id, user_id, "transfers_initiated")

    async def on_transfer_accepted(self, guild_id: int, user_id: int) -> None:
        await self._repo.increment(guild_id, user_id, "transfers_accepted")
        await self._repo.increment(guild_id, user_id, "active_tickets")

    async def on_reminder_sent(self, guild_id: int, user_id: int) -> None:
        await self._repo.increment(guild_id, user_id, "reminders_sent")

    async def on_satisfaction_received(
        self, guild_id: int, staff_id: int, rating: int
    ) -> None:
        await self._repo.add_satisfaction(guild_id, staff_id, rating)

    async def get_leaderboard(self, guild_id: int, limit: int = 10) -> list[dict]:
        return await self._repo.get_leaderboard(guild_id, limit)

    async def get_all_stats(self, guild_id: int) -> list[dict]:
        return await self._repo.get_all(guild_id)
