"""
/srules slash command — posts the formatted staff rules embed.
"""

from __future__ import annotations

import discord
from discord.ext import commands

from bot.utils import embeds as E
from bot.utils.logger import get_logger
import bot.utils.permissions as P
from bot.database.connection import init_mongo
from bot.database.repositories.guild_repo import GuildRepository
from bot.config import DEFAULT_STAFF_RULES

log = get_logger(__name__)


class RulesCog(commands.Cog):
    def __init__(self, bot: discord.Bot) -> None:
        self.bot = bot

    @discord.slash_command(name="srules", description="Post the staff support rules embed (Moderator+).")
    async def srules(
        self,
        ctx: discord.ApplicationContext,
        ephemeral: discord.Option(bool, description="Send privately (ephemeral)?", required=False) = False,
    ) -> None:
        db = await init_mongo()
        guild_repo = GuildRepository(db)
        guild_config = await guild_repo.get_dict(ctx.guild.id) or {}

        if not P.can_post_staff_rules(ctx.author, guild_config):
            await ctx.respond(embed=E.error("No Permission", "Moderators and above can post staff rules."), ephemeral=True)
            return

        # Use guild-specific rules if configured, otherwise default
        rules = guild_config.get("staff_rules") or DEFAULT_STAFF_RULES
        embed = E.staff_rules(rules)

        await ctx.respond(embed=embed, ephemeral=ephemeral)

    @discord.slash_command(name="setrules", description="Update the staff rules configuration (Admin only).")
    async def setrules(self, ctx: discord.ApplicationContext) -> None:
        """
        Opens a modal where the admin can provide a JSON payload for custom rules.
        For simplicity, directs admins to modify the database via the API or config.
        """
        db = await init_mongo()
        guild_repo = GuildRepository(db)
        guild_config = await guild_repo.get_dict(ctx.guild.id) or {}

        if not P.is_admin_or_above(ctx.author, guild_config):
            await ctx.respond(embed=E.error("No Permission", "Administrators only."), ephemeral=True)
            return

        embed = E.info(
            "Update Staff Rules",
            "To update staff rules, use the `/tsetup` wizard or modify the configuration via the dashboard API.\n\n"
            "The default rules are automatically applied on setup and can be customised "
            "by updating the `staff_rules` field in the guild configuration document.",
        )
        await ctx.respond(embed=embed, ephemeral=True)


def setup(bot: discord.Bot) -> None:
    bot.add_cog(RulesCog(bot))
