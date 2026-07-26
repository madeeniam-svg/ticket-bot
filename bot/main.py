"""
Main bot module — creates and configures the Pycord Bot instance.
All cogs (commands, events) are loaded here.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

import discord
from discord.ext import commands

from bot.config import get_config
from bot.utils.logger import configure_logging, get_logger

# ── Bootstrap ─────────────────────────────────────────────────────────────────

cfg = get_config()
configure_logging(level=cfg.LOG_LEVEL, log_file=cfg.LOG_FILE)
log = get_logger(__name__)

# ── Intents ───────────────────────────────────────────────────────────────────

intents = discord.Intents.default()
intents.message_content = True
intents.members = True
intents.guilds = True

# ── Bot instance ──────────────────────────────────────────────────────────────

bot = discord.Bot(
    intents=intents,
    description=f"{cfg.COMPANY_NAME} Support Bot",
    owner_ids=set(),  # Optionally populate via env
    debug_guilds=None,  # Set to [GUILD_ID] for faster slash command sync during dev
)

# ── Cog loader ────────────────────────────────────────────────────────────────

COGS: list[str] = [
    # Events (load first)
    "bot.events.on_ready",
    "bot.events.on_message",
    # Commands
    "bot.commands.setup",
    "bot.commands.tickets",
    "bot.commands.staff",
    "bot.commands.admin",
    "bot.commands.rules",
]


def load_cogs() -> None:
    """Load all cogs into the bot."""
    for cog_path in COGS:
        try:
            bot.load_extension(cog_path)
            log.info("Cog loaded", cog=cog_path)
        except Exception as exc:
            log.error("Failed to load cog", cog=cog_path, error=str(exc))
            raise


# ── Entry point ────────────────────────────────────────────────────────────────

def run() -> None:
    """Load cogs and start the bot."""
    load_cogs()
    log.info("Starting bot", company=cfg.COMPANY_NAME)
    bot.run(cfg.DISCORD_TOKEN)
