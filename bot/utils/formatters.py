"""
Formatting and sanitisation utilities for the Discord Ticket Bot.
"""

from __future__ import annotations

import re
import unicodedata
from datetime import datetime, timezone
from typing import Optional


def sanitise_channel_name(name: str, max_length: int = 100) -> str:
    """
    Convert a string into a valid Discord channel name.
    Lowercases, replaces spaces and special chars with hyphens.
    """
    name = name.lower().strip()
    name = unicodedata.normalize("NFKD", name)
    name = name.encode("ascii", "ignore").decode("ascii")
    name = re.sub(r"[^a-z0-9\-]", "-", name)
    name = re.sub(r"-{2,}", "-", name)
    name = name.strip("-")
    return name[:max_length] or "ticket"


def format_duration(seconds: float) -> str:
    """Return a human-readable duration string from seconds."""
    if seconds < 60:
        return f"{int(seconds)}s"
    if seconds < 3600:
        return f"{int(seconds // 60)}m {int(seconds % 60)}s"
    hours = int(seconds // 3600)
    minutes = int((seconds % 3600) // 60)
    if hours < 24:
        return f"{hours}h {minutes}m"
    days = hours // 24
    hours = hours % 24
    return f"{days}d {hours}h"


def format_minutes(minutes: float) -> str:
    """Return a human-readable duration from minutes."""
    return format_duration(minutes * 60)


def truncate(text: str, max_length: int = 1024, suffix: str = "…") -> str:
    """Truncate text to fit within Discord's field value limits."""
    if len(text) <= max_length:
        return text
    return text[: max_length - len(suffix)] + suffix


def ticket_channel_name(ticket_id: int, category_prefix: str, username: str) -> str:
    """Generate a clean, consistent ticket channel name."""
    safe_username = sanitise_channel_name(username)[:20]
    return f"ticket-{category_prefix}-{safe_username}-{ticket_id:04d}"


def utc_now() -> datetime:
    return datetime.now(tz=timezone.utc)


def timestamp_discord(dt: datetime, style: str = "R") -> str:
    """Return a Discord timestamp string. Styles: R=relative, F=full, D=date, T=time."""
    ts = int(dt.timestamp())
    return f"<t:{ts}:{style}>"


def plural(count: int, singular: str, plural_form: Optional[str] = None) -> str:
    """Return count with correctly pluralised word."""
    word = plural_form or f"{singular}s"
    return f"{count} {singular if count == 1 else word}"


def codeblock(text: str, lang: str = "") -> str:
    """Wrap text in a Discord code block."""
    return f"```{lang}\n{text}\n```"


def progress_bar(value: float, maximum: float, length: int = 10) -> str:
    """Return a Unicode progress bar string."""
    if maximum == 0:
        filled = 0
    else:
        filled = round((value / maximum) * length)
    filled = max(0, min(length, filled))
    bar = "█" * filled + "░" * (length - filled)
    pct = (value / maximum * 100) if maximum else 0
    return f"`{bar}` {pct:.0f}%"
