"""
/tsetup slash command — interactive setup wizard for administrators.
"""

from __future__ import annotations

import discord
from discord.ext import commands

from bot.utils import embeds as E
from bot.utils.logger import get_logger
import bot.utils.permissions as P
from bot.database.connection import init_mongo
from bot.database.repositories.guild_repo import GuildRepository

log = get_logger(__name__)


class SetupCog(commands.Cog):
    """Setup wizard command group."""

    def __init__(self, bot: discord.Bot) -> None:
        self.bot = bot

    @discord.slash_command(
        name="tsetup",
        description="Run the interactive ticket bot setup wizard (Admin only).",
    )
    async def tsetup(self, ctx: discord.ApplicationContext) -> None:
        """
        Launch the interactive setup wizard.
        Only the server owner or administrators may run this command.
        """
        # Permission check
        db = await init_mongo()
        guild_repo = GuildRepository(db)
        guild_config = await guild_repo.get_dict(ctx.guild.id) or {}

        if not P.can_run_setup(ctx.author, guild_config):
            await ctx.respond(
                embed=E.error(
                    "Access Denied",
                    "Only the server owner and administrators may run the setup wizard.",
                ),
                ephemeral=True,
            )
            return

        from bot.views.setup_views import SetupWizardView
        wizard = SetupWizardView(guild=ctx.guild, bot=self.bot)
        await wizard.start(ctx.interaction)

    @discord.slash_command(
        name="tconfig",
        description="View the current bot configuration (Admin only).",
    )
    async def tconfig(self, ctx: discord.ApplicationContext) -> None:
        db = await init_mongo()
        guild_repo = GuildRepository(db)
        guild_config = await guild_repo.get_dict(ctx.guild.id)

        if not P.can_run_setup(ctx.author, guild_config or {}):
            await ctx.respond(embed=E.error("Access Denied", "Admins only."), ephemeral=True)
            return

        if not guild_config:
            await ctx.respond(
                embed=E.warning("Not Configured", "Bot has not been set up yet. Run `/tsetup` to begin."),
                ephemeral=True,
            )
            return

        embed = E.setup_summary(guild_config, ctx.guild)
        embed.title = "⚙️  Current Configuration"
        embed.description = "Current ticket bot configuration for this server.\n━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
        await ctx.respond(embed=embed, ephemeral=True)


def setup(bot: discord.Bot) -> None:
    bot.add_cog(SetupCog(bot))
