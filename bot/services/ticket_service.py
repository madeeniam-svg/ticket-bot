"""
Core ticket service — business logic for creating, managing, and closing tickets.
"""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from typing import Optional

import discord
from motor.motor_asyncio import AsyncIOMotorDatabase

from bot.config import (
    TicketCategory, TicketStatus, Priority, AuditEvent,
    StaffRole, get_config,
)
from bot.database.connection import get_next_ticket_id
from bot.database.models import Ticket
from bot.database.repositories.ticket_repo import TicketRepository
from bot.database.repositories.guild_repo import GuildRepository
from bot.utils import embeds as E
from bot.utils.formatters import ticket_channel_name, utc_now
from bot.utils.logger import get_logger

log = get_logger(__name__)
cfg = get_config()


class TicketService:
    """
    Centralised business logic for all ticket operations.
    This service is the single point of truth for ticket lifecycle events.
    """

    def __init__(self, db: AsyncIOMotorDatabase, bot: discord.Bot) -> None:
        self._db = db
        self._ticket_repo = TicketRepository(db)
        self._guild_repo = GuildRepository(db)
        self._bot = bot

    # ── Creation ──────────────────────────────────────────────────────────────

    async def create_ticket(
        self,
        guild: discord.Guild,
        creator: discord.Member,
        category_key: str,
        modal_answers: dict[str, str],
        guild_config: dict,
    ) -> Optional[discord.TextChannel]:
        """
        Create a new ticket channel, store the ticket, and post the info embed.
        Returns the created channel or None on failure.
        """
        cat_meta = TicketCategory.get(category_key)
        default_priority = cat_meta.get("default_priority", Priority.NORMAL)
        prefix = cat_meta.get("prefix", "ticket")

        # Get ticket category (Discord category)
        ticket_category_id = guild_config.get("ticket_category_id")
        discord_category: Optional[discord.CategoryChannel] = None
        if ticket_category_id:
            discord_category = guild.get_channel(ticket_category_id)

        # Auto-increment ticket ID
        ticket_id = await get_next_ticket_id(self._db, guild.id)

        channel_name = ticket_channel_name(ticket_id, prefix, creator.name)

        # Build permission overwrites
        overwrites = self._build_overwrites(guild, creator, guild_config)

        try:
            channel = await guild.create_text_channel(
                name=channel_name,
                category=discord_category,
                overwrites=overwrites,
                topic=f"Ticket #{ticket_id:04d} | {creator} | {cat_meta['label']}",
                reason=f"Ticket #{ticket_id:04d} created by {creator}",
            )
        except discord.HTTPException as exc:
            log.error("Failed to create ticket channel", error=str(exc))
            return None

        # Persist the ticket
        now = utc_now()
        ticket = Ticket(
            guild_id=guild.id,
            ticket_id=ticket_id,
            channel_id=channel.id,
            creator_id=creator.id,
            category=category_key,
            priority=default_priority,
            status=TicketStatus.OPEN,
            modal_answers=modal_answers,
            created_at=now,
        )
        await self._ticket_repo.create(ticket)

        ticket_dict = ticket.to_dict()

        # Post the ticket info embed and action buttons
        info_embed = E.ticket_info(ticket_dict, creator)
        from bot.views.ticket_views import TicketControlView
        view = TicketControlView(ticket_dict)
        await channel.send(
            content=creator.mention,
            embed=info_embed,
            view=view,
        )

        # Staff countdown (staff-only ephemeral isn't possible here — post hidden in channel)
        # We skip the countdown message in the channel itself; it's shown ephemerally on demand

        log.info(
            "Ticket created",
            ticket_id=ticket_id,
            guild_id=guild.id,
            creator_id=creator.id,
            category=category_key,
        )
        return channel

    def _build_overwrites(
        self,
        guild: discord.Guild,
        creator: discord.Member,
        guild_config: dict,
    ) -> dict:
        """Build permission overwrites for the ticket channel."""
        overwrites: dict = {
            guild.default_role: discord.PermissionOverwrite(view_channel=False),
            creator: discord.PermissionOverwrite(
                view_channel=True,
                send_messages=True,
                read_message_history=True,
                attach_files=True,
                embed_links=True,
            ),
        }

        roles_config = guild_config.get("roles", {})
        for role_key in StaffRole.HIERARCHY:
            role_id = roles_config.get(role_key)
            if not role_id:
                continue
            role = guild.get_role(role_id)
            if not role:
                continue
            overwrites[role] = discord.PermissionOverwrite(
                view_channel=True,
                send_messages=True,
                read_message_history=True,
                manage_messages=True,
                attach_files=True,
                embed_links=True,
            )

        return overwrites

    # ── Claim ─────────────────────────────────────────────────────────────────

    async def claim_ticket(
        self,
        channel: discord.TextChannel,
        ticket: dict,
        claimer: discord.Member,
    ) -> bool:
        """Assign the ticket to a staff member. Returns True on success."""
        if ticket.get("claimer_id") and ticket.get("claimer_id") != claimer.id:
            return False  # Already claimed by someone else

        await self._ticket_repo.claim(channel.id, claimer.id)

        embed = E.success(
            "Ticket Claimed",
            f"{claimer.mention} has claimed this ticket and will be assisting you shortly.",
        )
        await channel.send(embed=embed)
        return True

    # ── Close ─────────────────────────────────────────────────────────────────

    async def close_ticket(
        self,
        channel: discord.TextChannel,
        ticket: dict,
        closer: discord.Member,
        guild_config: dict,
        generate_transcript: bool = True,
    ) -> None:
        """Close a ticket: generate transcript, send DMs, update DB, delete channel."""
        guild = channel.guild
        creator: Optional[discord.Member | discord.User] = None

        try:
            creator = await guild.fetch_member(ticket["creator_id"])
        except Exception:
            try:
                creator = await self._bot.fetch_user(ticket["creator_id"])
            except Exception:
                pass

        # Generate transcript
        if generate_transcript:
            from bot.services.transcript_service import TranscriptService
            ts_svc = TranscriptService(self._db)
            await ts_svc.generate(channel, ticket, guild)

        # Update DB
        await self._ticket_repo.close(channel.id, closer.id)

        # Post closure embed in channel
        closure_embed = E.ticket_closed(ticket, closer)
        await channel.send(embed=closure_embed)

        # Send satisfaction survey DM to creator
        if creator:
            try:
                from bot.views.satisfaction_views import SatisfactionView
                sat_embed = E.satisfaction_prompt(ticket)
                view = SatisfactionView(ticket, guild.id)
                await creator.send(embed=sat_embed, view=view)
            except Exception as exc:
                log.warning("Could not DM satisfaction survey", error=str(exc))

        log.info("Ticket closed", ticket_id=ticket["ticket_id"], closer_id=closer.id)

        # Delete channel after delay
        await asyncio.sleep(10)
        try:
            await channel.delete(reason=f"Ticket #{ticket['ticket_id']:04d} closed by {closer}")
        except discord.HTTPException as exc:
            log.warning("Could not delete ticket channel", error=str(exc))

    # ── Rename ────────────────────────────────────────────────────────────────

    async def rename_ticket(self, channel: discord.TextChannel, new_name: str) -> None:
        from bot.utils.formatters import sanitise_channel_name
        safe = sanitise_channel_name(new_name)
        await channel.edit(name=safe, reason="Ticket renamed by staff")
        await self._ticket_repo.update(channel.id, {})  # touch updated_at

    # ── Priority ──────────────────────────────────────────────────────────────

    async def set_priority(
        self,
        channel: discord.TextChannel,
        ticket: dict,
        new_priority: str,
        changer: discord.Member,
    ) -> None:
        old = ticket.get("priority", Priority.NORMAL)
        await self._ticket_repo.set_priority(channel.id, new_priority)

        embed = E.info(
            "Priority Updated",
            f"{changer.mention} changed the priority from "
            f"**{Priority.LABELS.get(old, old)}** to **{Priority.LABELS.get(new_priority, new_priority)}**.",
        )
        await channel.send(embed=embed)

    # ── User management ───────────────────────────────────────────────────────

    async def add_user(
        self,
        channel: discord.TextChannel,
        user: discord.Member,
        adder: discord.Member,
    ) -> None:
        await channel.set_permissions(
            user,
            view_channel=True,
            send_messages=True,
            read_message_history=True,
        )
        await self._ticket_repo.add_user(channel.id, user.id)
        embed = E.success("User Added", f"{user.mention} has been added to this ticket by {adder.mention}.")
        await channel.send(embed=embed)

    async def remove_user(
        self,
        channel: discord.TextChannel,
        ticket: dict,
        user: discord.Member,
        remover: discord.Member,
    ) -> None:
        # Don't remove the creator
        if user.id == ticket.get("creator_id"):
            return
        await channel.set_permissions(user, overwrite=None)
        await self._ticket_repo.remove_user(channel.id, user.id)
        embed = E.warning("User Removed", f"{user.mention} has been removed from this ticket by {remover.mention}.")
        await channel.send(embed=embed)

    # ── Transfer ──────────────────────────────────────────────────────────────

    async def request_transfer(
        self,
        channel: discord.TextChannel,
        ticket: dict,
        requester: discord.Member,
    ) -> None:
        await self._ticket_repo.set_transfer_pending(channel.id, True, requester.id)
        from bot.views.staff_views import TransferAcceptView
        embed = E.transfer_request(ticket, requester)
        view = TransferAcceptView(ticket, requester)
        await channel.send(embed=embed, view=view)

    async def accept_transfer(
        self,
        channel: discord.TextChannel,
        ticket: dict,
        accepter: discord.Member,
    ) -> None:
        await self._ticket_repo.set_transfer_pending(channel.id, False)
        await self._ticket_repo.claim(channel.id, accepter.id)
        embed = E.success(
            "Transfer Accepted",
            f"{accepter.mention} has accepted ownership of this ticket.",
        )
        await channel.send(embed=embed)

    # ── Notes ─────────────────────────────────────────────────────────────────

    async def add_note(
        self,
        channel_id: int,
        author: discord.Member,
        content: str,
    ) -> None:
        note = {
            "author_id": author.id,
            "content": content,
            "created_at": utc_now(),
        }
        await self._ticket_repo.add_note(channel_id, note)
