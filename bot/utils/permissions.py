"""
Permission checking utilities for the Discord Ticket Bot.
Provides helper functions to validate staff roles and action eligibility.
"""

from __future__ import annotations

import discord
from typing import Optional

from bot.config import StaffRole


async def get_guild_config(db, guild_id: int) -> Optional[dict]:
    """Fetch the guild configuration from the database."""
    return await db["guilds"].find_one({"guild_id": guild_id})


def _get_role(guild: discord.Guild, role_id: Optional[int]) -> Optional[discord.Role]:
    if role_id is None:
        return None
    return guild.get_role(role_id)


def _has_role(member: discord.Member, role_id: Optional[int]) -> bool:
    if not role_id:
        return False
    return any(r.id == role_id for r in member.roles)


def get_staff_level(member: discord.Member, config: dict) -> Optional[str]:
    """
    Return the highest staff role level the member holds, or None if not staff.

    Returns one of StaffRole constants in ascending order:
    support → moderator → administrator → senior_admin → owner
    """
    roles = config.get("roles", {})
    # Check from highest to lowest
    for level in reversed(StaffRole.HIERARCHY):
        role_id = roles.get(level)
        if role_id and _has_role(member, role_id):
            return level
    # Fallback: server owner always counts as owner
    if member.guild.owner_id == member.id:
        return StaffRole.OWNER
    # Fallback: Discord administrator permission
    if member.guild_permissions.administrator:
        return StaffRole.ADMINISTRATOR
    return None


def is_staff(member: discord.Member, config: dict) -> bool:
    """Return True if the member holds any support staff role."""
    return get_staff_level(member, config) is not None


def is_moderator_or_above(member: discord.Member, config: dict) -> bool:
    level = get_staff_level(member, config)
    if level is None:
        return False
    return StaffRole.HIERARCHY.index(level) >= StaffRole.HIERARCHY.index(StaffRole.MODERATOR)


def is_admin_or_above(member: discord.Member, config: dict) -> bool:
    level = get_staff_level(member, config)
    if level is None:
        return False
    return StaffRole.HIERARCHY.index(level) >= StaffRole.HIERARCHY.index(StaffRole.ADMINISTRATOR)


def is_senior_or_above(member: discord.Member, config: dict) -> bool:
    level = get_staff_level(member, config)
    if level is None:
        return False
    idx = StaffRole.HIERARCHY.index(level)
    # If SENIOR_ADMIN role doesn't exist in config, fall back to ADMINISTRATOR being "senior enough"
    senior_idx = StaffRole.HIERARCHY.index(StaffRole.SENIOR_ADMIN)
    return idx >= senior_idx


def is_owner_level(member: discord.Member, config: dict) -> bool:
    level = get_staff_level(member, config)
    if level is None:
        # Check Discord permissions
        return member.guild.owner_id == member.id or member.guild_permissions.administrator
    return level == StaffRole.OWNER


def can_run_setup(member: discord.Member, config: dict) -> bool:
    """Only the server owner and admins may run setup."""
    return (
        member.guild.owner_id == member.id
        or member.guild_permissions.administrator
        or is_admin_or_above(member, config)
    )


def can_claim_ticket(member: discord.Member, config: dict) -> bool:
    return is_staff(member, config)


def can_close_ticket(
    member: discord.Member,
    config: dict,
    ticket: dict,
    allow_creator: bool = True,
) -> bool:
    """
    Ticket can be closed by:
    - Any staff member
    - The ticket creator themselves
    """
    if allow_creator and ticket.get("creator_id") == member.id:
        return True
    return is_staff(member, config)


def can_delete_ticket(member: discord.Member, config: dict) -> bool:
    return is_moderator_or_above(member, config)


def can_override_claim(member: discord.Member, config: dict) -> bool:
    """Administrators and above can override ticket ownership."""
    return is_admin_or_above(member, config)


def can_change_priority(member: discord.Member, config: dict) -> bool:
    return is_moderator_or_above(member, config)


def can_transfer_ticket(
    member: discord.Member,
    config: dict,
    ticket: dict,
) -> bool:
    """Current claimer or admin can initiate a transfer."""
    if ticket.get("claimer_id") == member.id:
        return True
    return is_admin_or_above(member, config)


def can_accept_transfer(member: discord.Member, config: dict) -> bool:
    return is_staff(member, config)


def can_view_internal_notes(member: discord.Member, config: dict) -> bool:
    return is_staff(member, config)


def can_manage_notes(member: discord.Member, config: dict) -> bool:
    return is_staff(member, config)


def can_generate_transcript(member: discord.Member, config: dict, ticket: dict) -> bool:
    return is_staff(member, config)


def can_view_staff_stats(member: discord.Member, config: dict) -> bool:
    return is_staff(member, config)


def can_view_all_stats(member: discord.Member, config: dict) -> bool:
    return is_moderator_or_above(member, config)


def can_add_user(member: discord.Member, config: dict) -> bool:
    return is_staff(member, config)


def can_remove_user(member: discord.Member, config: dict) -> bool:
    return is_staff(member, config)


def can_rename_ticket(member: discord.Member, config: dict) -> bool:
    return is_staff(member, config)


def can_send_reminder(member: discord.Member, config: dict) -> bool:
    return is_staff(member, config)


def can_post_staff_rules(member: discord.Member, config: dict) -> bool:
    return is_moderator_or_above(member, config)
