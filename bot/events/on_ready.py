"""
on_ready event — runs once when the bot connects and is ready.
Initialises database connections, ensures indexes, and starts background services.
"""

from __future__ import annotations

import discord
from discord.ext import commands

from bot.database.connection import init_mongo, init_redis, ensure_indexes
from bot.utils.logger import get_logger

log = get_logger(__name__)


class ReadyCog(commands.Cog):
    def __init__(self, bot: discord.Bot) -> None:
        self.bot = bot

    @commands.Cog.listener()
    async def on_ready(self) -> None:
        log.info(
            "Bot connected",
            username=str(self.bot.user),
            guild_count=len(self.bot.guilds),
        )

        # Initialise database connections
        try:
            db = await init_mongo()
            await ensure_indexes(db)
        except Exception as exc:
            log.error("MongoDB initialisation failed", error=str(exc))
            return

        try:
            await init_redis()
        except Exception as exc:
            log.warning("Redis initialisation failed (non-fatal)", error=str(exc))

        # Start background services
        try:
            from bot.services.escalation_service import EscalationService, UnclaimedTicketService
            if not hasattr(self.bot, "_escalation_svc"):
                self.bot._escalation_svc = EscalationService(db, self.bot)
                self.bot._escalation_svc.start()
            if not hasattr(self.bot, "_unclaimed_svc"):
                self.bot._unclaimed_svc = UnclaimedTicketService(db, self.bot)
                self.bot._unclaimed_svc.start()
        except Exception as exc:
            log.error("Background service startup failed", error=str(exc))

        # Set bot presence
        await self.bot.change_presence(
            activity=discord.Activity(
                type=discord.ActivityType.watching,
                name="📫  Support Tickets",
            )
        )

        log.info("Bot fully initialised and ready")


def setup(bot: discord.Bot) -> None:
    bot.add_cog(ReadyCog(bot))
