"""
Administrative slash commands — override, escalation management, and reporting.
"""

from __future__ import annotations

import discord
from discord.ext import commands

from bot.utils import embeds as E
from bot.utils.logger import get_logger
import bot.utils.permissions as P
from bot.database.connection import init_mongo
from bot.database.repositories.guild_repo import GuildRepository
from bot.database.repositories.ticket_repo import TicketRepository
from bot.services.audit_service import AuditService
from bot.config import AuditEvent, Priority, TicketStatus, get_config

log = get_logger(__name__)
cfg = get_config()


class AdminCog(commands.Cog):
    def __init__(self, bot: discord.Bot) -> None:
        self.bot = bot

    # ── /override ─────────────────────────────────────────────────────────────

    @discord.slash_command(name="override", description="Override ticket ownership (Admin only).")
    async def override(
        self,
        ctx: discord.ApplicationContext,
        new_owner: discord.Option(discord.Member, description="Staff member to assign as new owner", required=True),
    ) -> None:
        db = await init_mongo()
        guild_repo = GuildRepository(db)
        guild_config = await guild_repo.get_dict(ctx.guild.id) or {}

        if not P.can_override_claim(ctx.author, guild_config):
            await ctx.respond(embed=E.error("No Permission", "Only administrators can override ticket ownership."), ephemeral=True)
            return

        ticket_repo = TicketRepository(db)
        ticket = await ticket_repo.get_by_channel(ctx.channel.id)
        if not ticket:
            await ctx.respond(embed=E.error("Not a Ticket", "Run this inside a ticket channel."), ephemeral=True)
            return

        old_claimer_id = ticket.get("claimer_id")
        await ticket_repo.claim(ctx.channel.id, new_owner.id)

        embed = E.success(
            "Ownership Override",
            f"{ctx.author.mention} has transferred ticket ownership to {new_owner.mention}.\n"
            + (f"Previous owner: <@{old_claimer_id}>" if old_claimer_id else "Ticket was unclaimed."),
        )
        await ctx.channel.send(embed=embed)

        audit_svc = AuditService(db, self.bot)
        await audit_svc.log(
            guild_id=ctx.guild.id,
            event_type=AuditEvent.ADMIN_OVERRIDE,
            description=f"{ctx.author.mention} overrode ticket #{ticket['ticket_id']:04d} ownership to {new_owner.mention}",
            actor=ctx.author,
            ticket_id=ticket["ticket_id"],
            target=new_owner,
        )

        await ctx.respond(embed=E.success("Done", f"Ticket assigned to {new_owner.mention}."), ephemeral=True)

    # ── /forceclose ────────────────────────────────────────────────────────────

    @discord.slash_command(name="forceclose", description="Force-close a ticket channel (Admin only).")
    async def forceclose(
        self,
        ctx: discord.ApplicationContext,
        reason: discord.Option(str, description="Reason for force-closure", required=False) = "Administrative action",
    ) -> None:
        db = await init_mongo()
        guild_repo = GuildRepository(db)
        guild_config = await guild_repo.get_dict(ctx.guild.id) or {}

        if not P.is_admin_or_above(ctx.author, guild_config):
            await ctx.respond(embed=E.error("No Permission", "Admins only."), ephemeral=True)
            return

        ticket_repo = TicketRepository(db)
        ticket = await ticket_repo.get_by_channel(ctx.channel.id)
        if not ticket:
            await ctx.respond(embed=E.error("Not a Ticket", "Run this inside a ticket channel."), ephemeral=True)
            return

        await ctx.respond(
            embed=E.warning("Force Closing", f"Ticket #{ticket['ticket_id']:04d} is being force-closed.\nReason: {reason}"),
        )

        from bot.services.ticket_service import TicketService
        svc = TicketService(db, self.bot)
        await svc.close_ticket(ctx.channel, ticket, ctx.author, guild_config, generate_transcript=True)

        audit_svc = AuditService(db, self.bot)
        await audit_svc.log(
            guild_id=ctx.guild.id,
            event_type=AuditEvent.TICKET_CLOSE,
            description=f"{ctx.author.mention} force-closed ticket #{ticket['ticket_id']:04d}: {reason}",
            actor=ctx.author,
            ticket_id=ticket["ticket_id"],
            extra_fields=[("📋 Reason", reason, False)],
        )

    # ── /setpriority ───────────────────────────────────────────────────────────

    @discord.slash_command(name="setpriority", description="Set ticket priority (Moderator+).")
    async def setpriority(
        self,
        ctx: discord.ApplicationContext,
        priority: discord.Option(
            str,
            description="New priority",
            choices=["low", "normal", "high", "urgent", "critical"],
            required=True,
        ),
    ) -> None:
        db = await init_mongo()
        guild_repo = GuildRepository(db)
        guild_config = await guild_repo.get_dict(ctx.guild.id) or {}

        if not P.can_change_priority(ctx.author, guild_config):
            await ctx.respond(embed=E.error("No Permission", "Moderator+ only."), ephemeral=True)
            return

        ticket_repo = TicketRepository(db)
        ticket = await ticket_repo.get_by_channel(ctx.channel.id)
        if not ticket:
            await ctx.respond(embed=E.error("Not a Ticket", "Run this inside a ticket channel."), ephemeral=True)
            return

        from bot.services.ticket_service import TicketService
        svc = TicketService(db, self.bot)
        await svc.set_priority(ctx.channel, ticket, priority, ctx.author)

        audit_svc = AuditService(db, self.bot)
        await audit_svc.log(
            guild_id=ctx.guild.id,
            event_type=AuditEvent.PRIORITY_CHANGE,
            description=f"{ctx.author.mention} set priority of #{ticket['ticket_id']:04d} to {Priority.LABELS.get(priority)}",
            actor=ctx.author,
            ticket_id=ticket["ticket_id"],
        )

        await ctx.respond(
            embed=E.success("Priority Updated", f"Priority set to **{Priority.LABELS.get(priority)}**."),
            ephemeral=True,
        )

    # ── /tickets ───────────────────────────────────────────────────────────────

    @discord.slash_command(name="tickets", description="List all open tickets (Admin).")
    async def list_tickets(
        self,
        ctx: discord.ApplicationContext,
        status: discord.Option(
            str,
            description="Filter by status",
            choices=["open", "claimed", "escalated", "all"],
            required=False,
        ) = "all",
    ) -> None:
        db = await init_mongo()
        guild_repo = GuildRepository(db)
        guild_config = await guild_repo.get_dict(ctx.guild.id) or {}

        if not P.is_moderator_or_above(ctx.author, guild_config):
            await ctx.respond(embed=E.error("No Permission", "Moderators only."), ephemeral=True)
            return

        ticket_repo = TicketRepository(db)
        if status == "all":
            tickets = await ticket_repo.get_open_tickets(ctx.guild.id)
        else:
            tickets = [
                t for t in await ticket_repo.get_open_tickets(ctx.guild.id)
                if t.get("status") == status
            ]

        if not tickets:
            await ctx.respond(embed=E.info("No Tickets", f"No `{status}` tickets found."), ephemeral=True)
            return

        from bot.config import TicketCategory
        embed = E.info(
            f"Open Tickets ({len(tickets)})",
            f"Showing `{status}` tickets.\n━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━",
        )
        for t in tickets[:15]:
            cat = TicketCategory.get(t.get("category", "general"))
            ch_mention = f"<#{t['channel_id']}>" if t.get("channel_id") else "—"
            claimer = f"<@{t['claimer_id']}>" if t.get("claimer_id") else "*Unclaimed*"
            embed.add_field(
                name=f"#{t['ticket_id']:04d} • {cat['emoji']} {cat['label'].split(' ', 1)[1]}",
                value=f"{ch_mention} | {TicketStatus.LABELS.get(t['status'], t['status'])} | {claimer}",
                inline=False,
            )

        await ctx.respond(embed=embed, ephemeral=True)


def setup(bot: discord.Bot) -> None:
    bot.add_cog(AdminCog(bot))
