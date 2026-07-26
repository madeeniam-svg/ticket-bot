"""
Audit logging service — records every important event to the database
and posts a corresponding embed to the guild's audit-log channel.
"""

from __future__ import annotations

from typing import Optional, Any

import discord
from motor.motor_asyncio import AsyncIOMotorDatabase

from bot.config import AuditEvent, Colours, get_config
from bot.database.models import AuditLog
from bot.database.repositories.audit_repo import AuditRepository
from bot.database.repositories.guild_repo import GuildRepository
from bot.utils import embeds as E
from bot.utils.logger import get_logger

log = get_logger(__name__)
cfg = get_config()

# Colour map per event type
_EVENT_COLOURS: dict[str, int] = {
    AuditEvent.TICKET_CREATE: Colours.SUCCESS,
    AuditEvent.TICKET_CLAIM: Colours.INFO,
    AuditEvent.TICKET_CLOSE: Colours.DANGER,
    AuditEvent.TICKET_DELETE: Colours.DANGER,
    AuditEvent.TICKET_RENAME: Colours.NEUTRAL,
    AuditEvent.PRIORITY_CHANGE: Colours.WARNING,
    AuditEvent.ESCALATION_TRIGGERED: Colours.DANGER,
    AuditEvent.SATISFACTION_SUBMITTED: Colours.GOLD,
    AuditEvent.SETUP_COMPLETED: Colours.SUCCESS,
    AuditEvent.BOT_ERROR: Colours.DANGER,
    AuditEvent.UNCLAIMED_AUTO_CLOSE: Colours.WARNING,
}


class AuditService:
    """Handles audit log recording and Discord channel posting."""

    def __init__(self, db: AsyncIOMotorDatabase, bot: discord.Bot) -> None:
        self._audit_repo = AuditRepository(db)
        self._guild_repo = GuildRepository(db)
        self._bot = bot

    async def log(
        self,
        guild_id: int,
        event_type: str,
        description: str,
        actor: Optional[discord.Member | discord.User] = None,
        ticket_id: Optional[int] = None,
        target: Optional[discord.Member | discord.User] = None,
        metadata: Optional[dict[str, Any]] = None,
        extra_fields: Optional[list[tuple[str, str, bool]]] = None,
        post_to_channel: bool = True,
    ) -> None:
        """
        Record an audit event to the database and optionally post it
        to the guild's configured audit-log channel.
        """
        entry = AuditLog(
            guild_id=guild_id,
            event_type=event_type,
            description=description,
            actor_id=actor.id if actor else None,
            ticket_id=ticket_id,
            target_id=target.id if target else None,
            metadata=metadata or {},
        )

        try:
            await self._audit_repo.insert(entry)
        except Exception as exc:
            log.error("Failed to insert audit log", event=event_type, error=str(exc))

        if not post_to_channel:
            return

        try:
            await self._post_to_channel(
                guild_id=guild_id,
                event_type=event_type,
                description=description,
                actor=actor,
                ticket_id=ticket_id,
                extra_fields=extra_fields,
            )
        except Exception as exc:
            log.warning("Failed to post audit event to channel", event=event_type, error=str(exc))

    async def _post_to_channel(
        self,
        guild_id: int,
        event_type: str,
        description: str,
        actor: Optional[discord.Member | discord.User],
        ticket_id: Optional[int],
        extra_fields: Optional[list[tuple[str, str, bool]]],
    ) -> None:
        guild_config = await self._guild_repo.get_dict(guild_id)
        if not guild_config:
            return

        audit_channel_id = guild_config.get("channels", {}).get("audit_log")
        if not audit_channel_id:
            return

        guild = self._bot.get_guild(guild_id)
        if not guild:
            return

        channel = guild.get_channel(audit_channel_id)
        if not isinstance(channel, discord.TextChannel):
            return

        colour = _EVENT_COLOURS.get(event_type, Colours.NEUTRAL)
        embed = E.audit_event(
            event_type=event_type,
            description=description,
            actor=actor,
            ticket_id=ticket_id,
            extra_fields=extra_fields,
            colour=colour,
        )

        await channel.send(embed=embed)

    async def search(
        self,
        guild_id: int,
        ticket_id: Optional[int] = None,
        actor_id: Optional[int] = None,
        event_type: Optional[str] = None,
        limit: int = 25,
    ) -> list[dict]:
        return await self._audit_repo.search(
            guild_id=guild_id,
            ticket_id=ticket_id,
            actor_id=actor_id,
            event_type=event_type,
            limit=limit,
        )
