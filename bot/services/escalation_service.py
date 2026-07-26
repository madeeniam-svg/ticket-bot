"""
Escalation service — monitors ticket response times and triggers automatic
escalations with staff notifications when SLA targets are breached.
"""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone, timedelta
from typing import Optional

import discord
from motor.motor_asyncio import AsyncIOMotorDatabase

from bot.config import Priority, AuditEvent, get_config
from bot.database.repositories.ticket_repo import TicketRepository
from bot.database.repositories.guild_repo import GuildRepository
from bot.utils import embeds as E
from bot.utils.logger import get_logger

log = get_logger(__name__)
cfg = get_config()

# Escalation response targets in minutes per priority
ESCALATION_MINUTES: dict[str, int] = {
    Priority.LOW: cfg.ESCALATION_LOW_MINUTES,
    Priority.NORMAL: cfg.ESCALATION_NORMAL_MINUTES,
    Priority.HIGH: cfg.ESCALATION_HIGH_MINUTES,
    Priority.URGENT: cfg.ESCALATION_URGENT_MINUTES,
    Priority.CRITICAL: cfg.ESCALATION_CRITICAL_MINUTES,
}


class EscalationService:
    """
    Background service that periodically checks all open claimed tickets
    and triggers escalations when response-time targets are exceeded.
    """

    def __init__(self, db: AsyncIOMotorDatabase, bot: discord.Bot) -> None:
        self._ticket_repo = TicketRepository(db)
        self._guild_repo = GuildRepository(db)
        self._bot = bot
        self._task: Optional[asyncio.Task] = None

    def start(self) -> None:
        """Start the background escalation loop."""
        if self._task is None or self._task.done():
            self._task = asyncio.create_task(self._loop())
            log.info("Escalation service started")

    def stop(self) -> None:
        if self._task and not self._task.done():
            self._task.cancel()
            log.info("Escalation service stopped")

    async def _loop(self) -> None:
        """Check escalations every 5 minutes."""
        await asyncio.sleep(10)  # Allow bot to fully initialise
        while True:
            try:
                await self._check_all_guilds()
            except asyncio.CancelledError:
                break
            except Exception as exc:
                log.error("Escalation loop error", error=str(exc))
            await asyncio.sleep(300)  # 5 minutes

    async def _check_all_guilds(self) -> None:
        for guild in self._bot.guilds:
            try:
                await self._check_guild(guild)
            except Exception as exc:
                log.error("Escalation check failed for guild", guild_id=guild.id, error=str(exc))

    async def _check_guild(self, guild: discord.Guild) -> None:
        guild_config = await self._guild_repo.get_dict(guild.id)
        if not guild_config or not guild_config.get("setup_complete"):
            return

        tickets = await self._ticket_repo.get_open_tickets(guild.id)
        now = datetime.now(tz=timezone.utc)

        for ticket in tickets:
            if ticket.get("escalated"):
                continue
            if ticket.get("status") not in ("claimed",):
                continue

            claimer_id = ticket.get("claimer_id")
            if not claimer_id:
                continue

            last_staff = ticket.get("last_staff_message_at") or ticket.get("claimed_at")
            if not last_staff:
                continue

            priority = ticket.get("priority", Priority.NORMAL)
            target_minutes = ESCALATION_MINUTES.get(priority, 720)

            elapsed_minutes = (now - last_staff).total_seconds() / 60
            if elapsed_minutes >= target_minutes:
                await self._trigger_escalation(ticket, guild, guild_config, elapsed_minutes)

    async def _trigger_escalation(
        self,
        ticket: dict,
        guild: discord.Guild,
        guild_config: dict,
        elapsed_minutes: float,
    ) -> None:
        channel_id = ticket.get("channel_id")
        if not channel_id:
            return

        channel = guild.get_channel(channel_id)
        if not isinstance(channel, discord.TextChannel):
            return

        priority = ticket.get("priority", Priority.NORMAL)
        reason = (
            f"No staff response for **{int(elapsed_minutes)} minutes** "
            f"(SLA target: {ESCALATION_MINUTES.get(priority, 720)} min)"
        )

        embed = E.escalation_alert(ticket, reason)

        # Determine which roles to ping
        roles = guild_config.get("roles", {})
        ping_role_ids = []
        if priority in (Priority.URGENT, Priority.CRITICAL):
            for key in ("senior_admin", "administrator", "owner"):
                if rid := roles.get(key):
                    ping_role_ids.append(rid)
        else:
            for key in ("administrator", "senior_admin", "owner"):
                if rid := roles.get(key):
                    ping_role_ids.append(rid)

        mentions = " ".join(f"<@&{rid}>" for rid in ping_role_ids) if ping_role_ids else ""

        await channel.send(content=mentions or None, embed=embed)

        # Mark ticket as escalated
        await self._ticket_repo.set_escalated(channel_id, True)

        # Post to audit log
        audit_channel_id = guild_config.get("channels", {}).get("audit_log")
        if audit_channel_id:
            audit_channel = guild.get_channel(audit_channel_id)
            if isinstance(audit_channel, discord.TextChannel):
                audit_embed = E.audit_event(
                    event_type=AuditEvent.ESCALATION_TRIGGERED,
                    description=f"Ticket #{ticket['ticket_id']:04d} escalated: {reason}",
                    ticket_id=ticket["ticket_id"],
                )
                await audit_channel.send(embed=audit_embed)

        log.info(
            "Ticket escalated",
            ticket_id=ticket["ticket_id"],
            guild_id=guild.id,
            priority=priority,
            elapsed_min=int(elapsed_minutes),
        )


class UnclaimedTicketService:
    """
    Background service that closes tickets that have been unclaimed for
    the configured duration (default 12 hours).
    """

    def __init__(self, db: AsyncIOMotorDatabase, bot: discord.Bot) -> None:
        self._ticket_repo = TicketRepository(db)
        self._guild_repo = GuildRepository(db)
        self._bot = bot
        self._task: Optional[asyncio.Task] = None

    def start(self) -> None:
        if self._task is None or self._task.done():
            self._task = asyncio.create_task(self._loop())
            log.info("Unclaimed ticket monitor started")

    def stop(self) -> None:
        if self._task and not self._task.done():
            self._task.cancel()

    async def _loop(self) -> None:
        await asyncio.sleep(30)
        while True:
            try:
                await self._check_all_guilds()
            except asyncio.CancelledError:
                break
            except Exception as exc:
                log.error("Unclaimed ticket monitor error", error=str(exc))
            await asyncio.sleep(600)  # Every 10 minutes

    async def _check_all_guilds(self) -> None:
        for guild in self._bot.guilds:
            try:
                await self._check_guild(guild)
            except Exception as exc:
                log.error("Unclaimed check failed", guild_id=guild.id, error=str(exc))

    async def _check_guild(self, guild: discord.Guild) -> None:
        guild_config = await self._guild_repo.get_dict(guild.id)
        if not guild_config or not guild_config.get("setup_complete"):
            return

        threshold_hours = cfg.UNCLAIMED_TICKET_HOURS
        threshold = datetime.now(tz=timezone.utc) - timedelta(hours=threshold_hours)
        unclaimed = await self._ticket_repo.get_unclaimed(guild.id)

        for ticket in unclaimed:
            created_at = ticket.get("created_at")
            if not created_at or created_at > threshold:
                continue

            channel_id = ticket.get("channel_id")
            if not channel_id:
                continue

            channel = guild.get_channel(channel_id)
            if not isinstance(channel, discord.TextChannel):
                continue

            await self._auto_close(ticket, channel, guild, guild_config)

    async def _auto_close(
        self,
        ticket: dict,
        channel: discord.TextChannel,
        guild: discord.Guild,
        guild_config: dict,
    ) -> None:
        from bot.services.transcript_service import TranscriptService
        from bot.database.connection import init_mongo

        # Notify the channel
        customer_embed = E.unclaimed_customer_notice(ticket)
        await channel.send(embed=customer_embed)

        # Generate transcript
        db = await init_mongo()
        ts_svc = TranscriptService(db)
        await ts_svc.generate(channel, ticket, guild)

        # Close the ticket
        await self._ticket_repo.close(ticket["channel_id"], self._bot.user.id)

        # DM the creator
        creator_id = ticket.get("creator_id")
        if creator_id:
            try:
                creator = await self._bot.fetch_user(creator_id)
                await creator.send(embed=customer_embed)
            except Exception:
                pass

        # Audit log
        audit_channel_id = guild_config.get("channels", {}).get("audit_log")
        if audit_channel_id:
            audit_channel = guild.get_channel(audit_channel_id)
            if isinstance(audit_channel, discord.TextChannel):
                embed = E.audit_event(
                    event_type=AuditEvent.UNCLAIMED_AUTO_CLOSE,
                    description=f"Ticket #{ticket['ticket_id']:04d} was automatically closed after {cfg.UNCLAIMED_TICKET_HOURS}h unclaimed.",
                    ticket_id=ticket["ticket_id"],
                )
                await audit_channel.send(embed=embed)

        log.info("Auto-closed unclaimed ticket", ticket_id=ticket["ticket_id"], guild_id=guild.id)

        # Delete channel after 30 seconds
        await asyncio.sleep(30)
        try:
            await channel.delete(reason="Auto-closed: unclaimed ticket")
        except discord.HTTPException:
            pass
