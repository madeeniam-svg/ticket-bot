"""
Guild configuration repository.
Handles all database operations for guild/server configuration.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional

from motor.motor_asyncio import AsyncIOMotorDatabase

from bot.database.models import GuildConfig
from bot.utils.logger import get_logger

log = get_logger(__name__)


class GuildRepository:
    """Repository for guild configuration documents."""

    def __init__(self, db: AsyncIOMotorDatabase) -> None:
        self._col = db["guilds"]

    async def get(self, guild_id: int) -> Optional[GuildConfig]:
        doc = await self._col.find_one({"guild_id": guild_id})
        if doc is None:
            return None
        return GuildConfig.from_dict(doc)

    async def get_dict(self, guild_id: int) -> Optional[dict]:
        """Return raw dict — avoids double-conversion for simple lookups."""
        return await self._col.find_one({"guild_id": guild_id})

    async def upsert(self, config: GuildConfig) -> None:
        config.updated_at = datetime.now(tz=timezone.utc)
        d = config.to_dict()
        await self._col.update_one(
            {"guild_id": config.guild_id},
            {"$set": d},
            upsert=True,
        )

    async def upsert_dict(self, guild_id: int, update: dict) -> None:
        """Partially update a guild config by merging the provided dict."""
        update["updated_at"] = datetime.now(tz=timezone.utc)
        await self._col.update_one(
            {"guild_id": guild_id},
            {"$set": update},
            upsert=True,
        )

    async def set_role(self, guild_id: int, role_key: str, role_id: Optional[int]) -> None:
        await self.upsert_dict(guild_id, {f"roles.{role_key}": role_id})

    async def set_channel(self, guild_id: int, channel_key: str, channel_id: Optional[int]) -> None:
        await self.upsert_dict(guild_id, {f"channels.{channel_key}": channel_id})

    async def set_ticket_category(self, guild_id: int, category_id: int) -> None:
        await self.upsert_dict(guild_id, {"ticket_category_id": category_id})

    async def set_setup_complete(self, guild_id: int, complete: bool = True) -> None:
        await self.upsert_dict(guild_id, {"setup_complete": complete})

    async def set_staff_rules(self, guild_id: int, rules: list[dict]) -> None:
        await self.upsert_dict(guild_id, {"staff_rules": rules})

    async def exists(self, guild_id: int) -> bool:
        doc = await self._col.find_one({"guild_id": guild_id}, {"_id": 1})
        return doc is not None

    async def is_setup(self, guild_id: int) -> bool:
        doc = await self._col.find_one({"guild_id": guild_id}, {"setup_complete": 1})
        if doc is None:
            return False
        return bool(doc.get("setup_complete"))
