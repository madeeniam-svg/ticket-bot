"""
on_message event — tracks staff messages in ticket channels to update
'last_staff_message_at' for escalation SLA calculations.
"""

from __future__ import annotations

import discord
from discord.ext import commands

from bot.database.connection import init_mongo
from bot.database.repositories.ticket_repo import TicketRepository
from bot.database.repositories.guild_repo import GuildRepository
from bot.utils.formatters import utc_now
from bot.utils.logger import get_logger
import bot.utils.permissions as P

log = get_logger(__name__)


class MessageCog(commands.Cog):
    def __init__(self, bot: discord.Bot) -> None:
        self.bot = bot

    @commands.Cog.listener()
    async def on_message(self, message: discord.Message) -> None:
        """Track staff messages inside ticket channels for SLA purposes."""
        # Ignore DMs, bot messages, and system messages
        if not message.guild or message.author.bot or not message.content:
            return

        try:
            db = await init_mongo()
            ticket_repo = TicketRepository(db)

            # Check if this channel is a ticket
            ticket = await ticket_repo.get_by_channel(message.channel.id)
            if not ticket:
                return

            # Only update for staff messages
            guild_repo = GuildRepository(db)
            guild_config = await guild_repo.get_dict(message.guild.id) or {}
            member = message.author if isinstance(message.author, discord.Member) else None
            if not member:
                try:
                    member = await message.guild.fetch_member(message.author.id)
                except Exception:
                    return

            if P.is_staff(member, guild_config):
                await ticket_repo.set_last_staff_message(message.channel.id, utc_now())

        except Exception as exc:
            log.error("on_message handler error", error=str(exc))

    @commands.Cog.listener()
    async def on_application_command_error(
        self, ctx: discord.ApplicationContext, error: Exception
    ) -> None:
        """Global slash command error handler."""
        from bot.utils import embeds as E

        if isinstance(error, commands.CommandOnCooldown):
            await ctx.respond(
                embed=E.warning("Slow down!", f"Try again in `{error.retry_after:.1f}s`."),
                ephemeral=True,
            )
        elif isinstance(error, commands.MissingPermissions):
            await ctx.respond(
                embed=E.error("Missing Permissions", "You don't have the required permissions."),
                ephemeral=True,
            )
        else:
            log.error("Unhandled command error", command=ctx.command, error=str(error))
            try:
                await ctx.respond(
                    embed=E.error("Unexpected Error", "Something went wrong. Please try again."),
                    ephemeral=True,
                )
            except Exception:
                pass


def setup(bot: discord.Bot) -> None:
    bot.add_cog(MessageCog(bot))
