"""
Ticket-related slash commands — panel refresh, info, add/remove users.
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
from bot.config import get_config

log = get_logger(__name__)
cfg = get_config()


class TicketsCog(commands.Cog):
    def __init__(self, bot: discord.Bot) -> None:
        self.bot = bot

    # ── /panel ─────────────────────────────────────────────────────────────────

    @discord.slash_command(name="panel", description="(Re)post the ticket panel in the configured channel (Admin only).")
    async def panel(self, ctx: discord.ApplicationContext) -> None:
        db = await init_mongo()
        guild_repo = GuildRepository(db)
        guild_config = await guild_repo.get_dict(ctx.guild.id) or {}

        if not P.is_admin_or_above(ctx.author, guild_config):
            await ctx.respond(embed=E.error("No Permission", "Administrators only."), ephemeral=True)
            return

        panel_channel_id = guild_config.get("channels", {}).get("ticket_panel")
        if not panel_channel_id:
            await ctx.respond(
                embed=E.error("Not Configured", "No ticket panel channel configured. Run `/tsetup` first."),
                ephemeral=True,
            )
            return

        ch = ctx.guild.get_channel(panel_channel_id)
        if not isinstance(ch, discord.TextChannel):
            await ctx.respond(embed=E.error("Channel Not Found", "Ticket panel channel not found."), ephemeral=True)
            return

        from bot.views.staff_views import TicketPanelView
        panel_embed = E.ticket_panel(ctx.guild)
        view = TicketPanelView(guild_config=guild_config, bot=self.bot)
        await ch.send(embed=panel_embed, view=view)

        await ctx.respond(embed=E.success("Panel Posted", f"Ticket panel posted in {ch.mention}."), ephemeral=True)

    # ── /ticketinfo ────────────────────────────────────────────────────────────

    @discord.slash_command(name="ticketinfo", description="View detailed information about the current ticket.")
    async def ticketinfo(self, ctx: discord.ApplicationContext) -> None:
        db = await init_mongo()
        guild_repo = GuildRepository(db)
        guild_config = await guild_repo.get_dict(ctx.guild.id) or {}

        if not P.is_staff(ctx.author, guild_config):
            await ctx.respond(embed=E.error("No Permission", "Staff only."), ephemeral=True)
            return

        ticket_repo = TicketRepository(db)
        ticket = await ticket_repo.get_by_channel(ctx.channel.id)
        if not ticket:
            await ctx.respond(embed=E.error("Not a Ticket", "This command must be run inside a ticket channel."), ephemeral=True)
            return

        try:
            creator = await ctx.guild.fetch_member(ticket["creator_id"])
        except Exception:
            creator = None

        claimer = None
        if ticket.get("claimer_id"):
            try:
                claimer = await ctx.guild.fetch_member(ticket["claimer_id"])
            except Exception:
                pass

        embed = E.ticket_info(ticket, creator, claimer, ctx.guild)
        await ctx.respond(embed=embed, ephemeral=True)

    # ── /adduser ───────────────────────────────────────────────────────────────

    @discord.slash_command(name="adduser", description="Add a user to the current ticket.")
    async def adduser(
        self,
        ctx: discord.ApplicationContext,
        user: discord.Option(discord.Member, description="User to add", required=True),
    ) -> None:
        db = await init_mongo()
        guild_repo = GuildRepository(db)
        guild_config = await guild_repo.get_dict(ctx.guild.id) or {}

        if not P.can_add_user(ctx.author, guild_config):
            await ctx.respond(embed=E.error("No Permission", "Staff only."), ephemeral=True)
            return

        ticket_repo = TicketRepository(db)
        ticket = await ticket_repo.get_by_channel(ctx.channel.id)
        if not ticket:
            await ctx.respond(embed=E.error("Not a Ticket", "Run this inside a ticket channel."), ephemeral=True)
            return

        from bot.services.ticket_service import TicketService
        from bot.services.audit_service import AuditService
        from bot.config import AuditEvent

        svc = TicketService(db, self.bot)
        await svc.add_user(ctx.channel, user, ctx.author)

        audit = AuditService(db, self.bot)
        await audit.log(
            guild_id=ctx.guild.id,
            event_type=AuditEvent.USER_ADDED,
            description=f"{ctx.author.mention} added {user.mention} to ticket #{ticket['ticket_id']:04d}",
            actor=ctx.author,
            ticket_id=ticket["ticket_id"],
            target=user,
        )

        await ctx.respond(embed=E.success("User Added", f"{user.mention} has been added to this ticket."), ephemeral=True)

    # ── /removeuser ────────────────────────────────────────────────────────────

    @discord.slash_command(name="removeuser", description="Remove a user from the current ticket.")
    async def removeuser(
        self,
        ctx: discord.ApplicationContext,
        user: discord.Option(discord.Member, description="User to remove", required=True),
    ) -> None:
        db = await init_mongo()
        guild_repo = GuildRepository(db)
        guild_config = await guild_repo.get_dict(ctx.guild.id) or {}

        if not P.can_remove_user(ctx.author, guild_config):
            await ctx.respond(embed=E.error("No Permission", "Staff only."), ephemeral=True)
            return

        ticket_repo = TicketRepository(db)
        ticket = await ticket_repo.get_by_channel(ctx.channel.id)
        if not ticket:
            await ctx.respond(embed=E.error("Not a Ticket", "Run this inside a ticket channel."), ephemeral=True)
            return

        if user.id == ticket.get("creator_id"):
            await ctx.respond(embed=E.error("Cannot Remove", "You cannot remove the ticket creator."), ephemeral=True)
            return

        from bot.services.ticket_service import TicketService
        from bot.services.audit_service import AuditService
        from bot.config import AuditEvent

        svc = TicketService(db, self.bot)
        await svc.remove_user(ctx.channel, ticket, user, ctx.author)

        audit = AuditService(db, self.bot)
        await audit.log(
            guild_id=ctx.guild.id,
            event_type=AuditEvent.USER_REMOVED,
            description=f"{ctx.author.mention} removed {user.mention} from ticket #{ticket['ticket_id']:04d}",
            actor=ctx.author,
            ticket_id=ticket["ticket_id"],
            target=user,
        )

        await ctx.respond(embed=E.success("User Removed", f"{user.mention} has been removed from this ticket."), ephemeral=True)

    # ── /opencount ─────────────────────────────────────────────────────────────

    @discord.slash_command(name="opencount", description="Show the number of currently open tickets.")
    async def opencount(self, ctx: discord.ApplicationContext) -> None:
        db = await init_mongo()
        guild_repo = GuildRepository(db)
        guild_config = await guild_repo.get_dict(ctx.guild.id) or {}

        if not P.is_staff(ctx.author, guild_config):
            await ctx.respond(embed=E.error("No Permission", "Staff only."), ephemeral=True)
            return

        ticket_repo = TicketRepository(db)
        count = await ticket_repo.count_open(ctx.guild.id)
        await ctx.respond(
            embed=E.info("Open Tickets", f"There are currently **{count}** open ticket(s) in this server."),
            ephemeral=True,
        )


def setup(bot: discord.Bot) -> None:
    bot.add_cog(TicketsCog(bot))
