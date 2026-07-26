"""
Staff slash commands — statistics, leaderboard, reminders, and audit search.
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
from bot.services.staff_service import StaffService
from bot.services.audit_service import AuditService
from bot.config import AuditEvent, get_config

log = get_logger(__name__)
cfg = get_config()


class StaffCog(commands.Cog):
    def __init__(self, bot: discord.Bot) -> None:
        self.bot = bot

    # ── /stats ─────────────────────────────────────────────────────────────────

    @discord.slash_command(name="stats", description="View your own or another staff member's performance statistics.")
    async def stats(
        self,
        ctx: discord.ApplicationContext,
        member: discord.Option(discord.Member, description="Staff member to view (leave blank for yourself)", required=False) = None,
    ) -> None:
        db = await init_mongo()
        guild_repo = GuildRepository(db)
        guild_config = await guild_repo.get_dict(ctx.guild.id) or {}

        if not P.can_view_staff_stats(ctx.author, guild_config):
            await ctx.respond(embed=E.error("No Permission", "Only staff can view statistics."), ephemeral=True)
            return

        target = member or ctx.author
        if target.id != ctx.author.id and not P.can_view_all_stats(ctx.author, guild_config):
            await ctx.respond(embed=E.error("No Permission", "You can only view your own stats."), ephemeral=True)
            return

        staff_svc = StaffService(db)
        stats_obj = await staff_svc.get_stats(ctx.guild.id, target.id)

        if not stats_obj:
            await ctx.respond(
                embed=E.info("No Statistics", f"No performance data found for {target.mention} yet."),
                ephemeral=True,
            )
            return

        embed = E.staff_stats(target, stats_obj.to_dict())
        await ctx.respond(embed=embed, ephemeral=True)

    # ── /leaderboard ───────────────────────────────────────────────────────────

    @discord.slash_command(name="leaderboard", description="View the support team leaderboard.")
    async def leaderboard(self, ctx: discord.ApplicationContext) -> None:
        db = await init_mongo()
        guild_repo = GuildRepository(db)
        guild_config = await guild_repo.get_dict(ctx.guild.id) or {}

        if not P.can_view_staff_stats(ctx.author, guild_config):
            await ctx.respond(embed=E.error("No Permission", "Staff only."), ephemeral=True)
            return

        staff_svc = StaffService(db)
        entries = await staff_svc.get_leaderboard(ctx.guild.id, limit=10)
        embed = E.leaderboard(entries, ctx.guild)
        await ctx.respond(embed=embed)

    # ── /reminder ─────────────────────────────────────────────────────────────

    @discord.slash_command(name="reminder", description="Send a DM reminder to a ticket's creator.")
    async def reminder(
        self,
        ctx: discord.ApplicationContext,
        ticket_channel: discord.Option(discord.TextChannel, description="The ticket channel", required=True),
    ) -> None:
        db = await init_mongo()
        guild_repo = GuildRepository(db)
        guild_config = await guild_repo.get_dict(ctx.guild.id) or {}

        if not P.can_send_reminder(ctx.author, guild_config):
            await ctx.respond(embed=E.error("No Permission", "Staff only."), ephemeral=True)
            return

        ticket_repo = TicketRepository(db)
        ticket = await ticket_repo.get_by_channel(ticket_channel.id)
        if not ticket:
            await ctx.respond(embed=E.error("Not a Ticket", "That channel is not a ticket."), ephemeral=True)
            return

        # Show modal for optional custom message
        from bot.modals.staff_modals import ReminderMessageModal
        modal = ReminderMessageModal()
        await ctx.send_modal(modal)
        await modal.wait()
        custom_message = modal.result

        # DM the creator
        try:
            creator = await self.bot.fetch_user(ticket["creator_id"])
            dm_embed = E.reminder_dm(ticket, custom_message)
            await creator.send(embed=dm_embed)
        except discord.Forbidden:
            await ctx.respond(
                embed=E.error("DM Failed", "Could not send a DM to the ticket creator (DMs may be disabled)."),
                ephemeral=True,
            )
            return

        # Update DB
        await ticket_repo.increment_reminder_count(ticket_channel.id)

        # Staff stats
        staff_svc = StaffService(db)
        await staff_svc.on_reminder_sent(ctx.guild.id, ctx.author.id)

        # Audit log
        audit_svc = AuditService(db, self.bot)
        await audit_svc.log(
            guild_id=ctx.guild.id,
            event_type=AuditEvent.REMINDER_SENT,
            description=f"{ctx.author.mention} sent a reminder for ticket #{ticket['ticket_id']:04d}",
            actor=ctx.author,
            ticket_id=ticket["ticket_id"],
            extra_fields=[("📝 Custom Message", custom_message or "*None*", False)] if custom_message else None,
        )

        await ctx.respond(
            embed=E.success("Reminder Sent", f"A reminder DM has been sent to <@{ticket['creator_id']}>."),
            ephemeral=True,
        )

    # ── /audit ─────────────────────────────────────────────────────────────────

    @discord.slash_command(name="audit", description="Search audit logs (Admin only).")
    async def audit(
        self,
        ctx: discord.ApplicationContext,
        ticket_id: discord.Option(int, description="Filter by ticket ID", required=False) = None,
        user: discord.Option(discord.Member, description="Filter by user/actor", required=False) = None,
        event_type: discord.Option(str, description="Filter by event type (e.g. ticket_claim)", required=False) = None,
    ) -> None:
        db = await init_mongo()
        guild_repo = GuildRepository(db)
        guild_config = await guild_repo.get_dict(ctx.guild.id) or {}

        if not P.is_admin_or_above(ctx.author, guild_config):
            await ctx.respond(embed=E.error("No Permission", "Administrators only."), ephemeral=True)
            return

        audit_svc = AuditService(db, self.bot)
        results = await audit_svc.search(
            guild_id=ctx.guild.id,
            ticket_id=ticket_id,
            actor_id=user.id if user else None,
            event_type=event_type,
            limit=15,
        )

        if not results:
            await ctx.respond(embed=E.info("No Results", "No audit log entries found for the given filters."), ephemeral=True)
            return

        embed = E.info(
            f"Audit Log — {len(results)} Result(s)",
            "Recent audit events matching your search.\n━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━",
        )
        for entry in results[:10]:
            ts = entry.get("created_at")
            ts_str = f"<t:{int(ts.timestamp())}:R>" if ts else ""
            embed.add_field(
                name=f"`{entry.get('event_type', '?')}` {ts_str}",
                value=entry.get("description", "")[:200],
                inline=False,
            )

        await ctx.respond(embed=embed, ephemeral=True)

    # ── /mytickets ──────────────────────────────────────────────────────────────

    @discord.slash_command(name="mytickets", description="List your currently active claimed tickets.")
    async def mytickets(self, ctx: discord.ApplicationContext) -> None:
        db = await init_mongo()
        guild_repo = GuildRepository(db)
        guild_config = await guild_repo.get_dict(ctx.guild.id) or {}

        if not P.is_staff(ctx.author, guild_config):
            await ctx.respond(embed=E.error("No Permission", "Staff only."), ephemeral=True)
            return

        ticket_repo = TicketRepository(db)
        tickets = await ticket_repo.get_claimed_by(ctx.guild.id, ctx.author.id)

        if not tickets:
            await ctx.respond(embed=E.info("No Active Tickets", "You have no currently claimed tickets."), ephemeral=True)
            return

        from bot.config import TicketCategory, Priority
        embed = E.info(
            f"Your Active Tickets ({len(tickets)})",
            "Tickets currently assigned to you.\n━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━",
        )
        for t in tickets[:15]:
            cat = TicketCategory.get(t.get("category", "general"))
            ch_mention = f"<#{t['channel_id']}>" if t.get("channel_id") else "Unknown"
            embed.add_field(
                name=f"#{t['ticket_id']:04d} — {cat['label']}",
                value=f"{ch_mention} | {Priority.LABELS.get(t.get('priority', 'normal'), 'Normal')}",
                inline=False,
            )

        await ctx.respond(embed=embed, ephemeral=True)


def setup(bot: discord.Bot) -> None:
    bot.add_cog(StaffCog(bot))
