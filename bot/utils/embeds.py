"""
Centralised embed factory for the Discord Ticket Bot.
All user-facing embeds are constructed here to ensure visual consistency.
"""

from __future__ import annotations

import discord
from datetime import datetime, timezone
from typing import Optional, Any

from bot.config import Colours, Priority, TicketCategory, TicketStatus, StaffRole, get_config


cfg = get_config()

# ── Helper ─────────────────────────────────────────────────────────────────────

def _now() -> datetime:
    return datetime.now(tz=timezone.utc)


def _base(
    title: str,
    description: str = "",
    colour: int = Colours.PRIMARY,
    footer_text: Optional[str] = None,
    thumbnail_url: Optional[str] = None,
    image_url: Optional[str] = None,
    timestamp: bool = True,
) -> discord.Embed:
    """Create a base embed with consistent styling."""
    embed = discord.Embed(
        title=title,
        description=description or "",
        colour=colour,
        timestamp=_now() if timestamp else None,
    )
    embed.set_footer(
        text=footer_text or f"{cfg.COMPANY_NAME} • Support System",
        icon_url=None,
    )
    if thumbnail_url:
        embed.set_thumbnail(url=thumbnail_url)
    if image_url:
        embed.set_image(url=image_url)
    return embed


# ── Generic status embeds ──────────────────────────────────────────────────────

def success(title: str, description: str = "") -> discord.Embed:
    return _base(f"✅  {title}", description, Colours.SUCCESS)


def error(title: str, description: str = "") -> discord.Embed:
    return _base(f"❌  {title}", description, Colours.DANGER)


def warning(title: str, description: str = "") -> discord.Embed:
    return _base(f"⚠️  {title}", description, Colours.WARNING)


def info(title: str, description: str = "") -> discord.Embed:
    return _base(f"ℹ️  {title}", description, Colours.INFO)


def loading(title: str, description: str = "") -> discord.Embed:
    return _base(f"⏳  {title}", description, Colours.NEUTRAL)


# ── Ticket panel ──────────────────────────────────────────────────────────────

def ticket_panel(guild: discord.Guild) -> discord.Embed:
    """Main ticket creation panel embed."""
    embed = _base(
        title=f"🎫  {cfg.COMPANY_NAME} Support",
        description=(
            "Welcome to our support centre! We're here to help you with any queries.\n\n"
            "**To open a ticket**, select the appropriate category from the menu below.\n"
            "Our team will respond as quickly as possible.\n\n"
            "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
        ),
        colour=Colours.PRIMARY,
        thumbnail_url=guild.icon.url if guild.icon else None,
    )
    cats = TicketCategory.META
    lines = "\n".join(
        f"{m['emoji']}  **{m['label'].split(' ', 1)[1]}** — {m['description']}"
        for m in cats.values()
    )
    embed.add_field(name="📂  Categories", value=lines, inline=False)
    embed.add_field(
        name="ℹ️  Guidelines",
        value=(
            "• One ticket per issue — do not open duplicate tickets.\n"
            "• Provide as much detail as possible.\n"
            "• Be respectful to our support team.\n"
            f"• Email: `{cfg.SUPPORT_EMAIL}` | Website: {cfg.WEBSITE_URL}"
        ),
        inline=False,
    )
    embed.set_footer(text=f"{cfg.COMPANY_NAME} • Support System  •  Use the menu below to get started")
    return embed


# ── Ticket info embed ─────────────────────────────────────────────────────────

def ticket_info(
    ticket: dict,
    creator: discord.Member | discord.User,
    claimer: Optional[discord.Member | discord.User] = None,
    guild: Optional[discord.Guild] = None,
) -> discord.Embed:
    """Full ticket information embed shown at the top of every ticket channel."""
    cat_key = ticket.get("category", "general")
    cat_meta = TicketCategory.get(cat_key)
    priority = ticket.get("priority", Priority.NORMAL)
    status = ticket.get("status", TicketStatus.OPEN)

    embed = _base(
        title=f"{cat_meta['emoji']}  Ticket #{ticket['ticket_id']:04d}",
        description=(
            f"**{cat_meta['label']}**\n"
            "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
        ),
        colour=Priority.COLOURS.get(priority, Colours.PRIMARY),
        thumbnail_url=creator.display_avatar.url if creator else None,
    )

    embed.add_field(name="👤  Creator", value=creator.mention if creator else "Unknown", inline=True)
    embed.add_field(name="📌  Status", value=TicketStatus.LABELS.get(status, status), inline=True)
    embed.add_field(name="🎯  Priority", value=Priority.LABELS.get(priority, priority), inline=True)

    embed.add_field(
        name="🛡️  Assigned Staff",
        value=claimer.mention if claimer else "*Unclaimed — awaiting staff*",
        inline=True,
    )
    embed.add_field(
        name="🕐  Created",
        value=f"<t:{int(ticket['created_at'].timestamp())}:R>",
        inline=True,
    )
    embed.add_field(name="🆔  Ticket ID", value=f"`{ticket['ticket_id']:04d}`", inline=True)

    # Show modal answers if present
    if answers := ticket.get("modal_answers"):
        qa_lines = "\n".join(f"**{q}**\n{a}" for q, a in answers.items() if a)
        if qa_lines:
            embed.add_field(name="📝  Details", value=qa_lines[:1024], inline=False)

    embed.set_footer(text=f"Ticket ID: {ticket['ticket_id']:04d}  •  {cfg.COMPANY_NAME}")
    return embed


# ── Staff claim countdown embed (staff-only, ephemeral) ───────────────────────

def staff_claim_countdown(ticket: dict, hours_remaining: float) -> discord.Embed:
    """
    Countdown embed visible only to staff — customers never see this.
    Shows how much time remains before the ticket is auto-closed.
    """
    hrs = int(hours_remaining)
    mins = int((hours_remaining - hrs) * 60)
    urgency = Colours.DANGER if hours_remaining < 2 else (Colours.WARNING if hours_remaining < 6 else Colours.INFO)

    embed = _base(
        title="⏰  Staff Claim Countdown",
        description=(
            f"**Ticket #{ticket['ticket_id']:04d}** has not been claimed.\n\n"
            f"⚠️  Auto-close in **{hrs}h {mins}m**\n"
            "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
            "*This message is only visible to support staff.*"
        ),
        colour=urgency,
    )
    embed.add_field(
        name="Action Required",
        value="Click **🎯 Claim** to take ownership of this ticket and stop the countdown.",
        inline=False,
    )
    return embed


# ── Setup wizard embeds ────────────────────────────────────────────────────────

def setup_welcome() -> discord.Embed:
    embed = _base(
        title="⚙️  Ticket Bot Setup Wizard",
        description=(
            f"Welcome to the **{cfg.COMPANY_NAME}** Ticket Bot setup!\n\n"
            "This wizard will guide you through configuring the bot step-by-step.\n"
            "You can exit at any time by dismissing this message.\n\n"
            "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
        ),
        colour=Colours.PRIMARY,
    )
    embed.add_field(
        name="📋  What we'll configure",
        value=(
            "1️⃣  Staff roles (Support → Owner)\n"
            "2️⃣  Ticket panel channel\n"
            "3️⃣  Ticket category\n"
            "4️⃣  Audit log channel\n"
            "5️⃣  Validation & summary"
        ),
        inline=False,
    )
    embed.add_field(
        name="💡  Tip",
        value="If you skip a step, the bot will **automatically create** the resource with sensible defaults.",
        inline=False,
    )
    return embed


def setup_role_step(role_key: str, step: int, total: int) -> discord.Embed:
    info_map = StaffRole.LABELS
    emoji_map = StaffRole.EMOJIS
    label = info_map.get(role_key, role_key)
    emoji = emoji_map.get(role_key, "🛡️")
    desc_map = {
        StaffRole.SUPPORT: "Front-line ticket handlers. Can claim and respond to tickets.",
        StaffRole.MODERATOR: "Intermediate staff. Can rename, add/remove users, and change priority.",
        StaffRole.ADMINISTRATOR: "Full ticket management including deletion and configuration.",
        StaffRole.SENIOR_ADMIN: "Optional — senior oversight role with override capabilities.",
        StaffRole.OWNER: "Highest privilege. Can run setup and override all actions.",
    }
    embed = _base(
        title=f"{emoji}  Role Setup — Step {step}/{total}",
        description=(
            f"**Configuring: {label}**\n"
            f"{desc_map.get(role_key, '')}\n\n"
            "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
            "Select an **existing role** from the dropdown below,\n"
            "or click **Skip / Auto-Create** to let the bot create one."
        ),
        colour=Colours.PRIMARY,
    )
    if role_key == StaffRole.SENIOR_ADMIN:
        embed.add_field(name="ℹ️  Note", value="This role is **optional**. You can safely skip it.", inline=False)
    return embed


def setup_channel_step(step_name: str, step: int, total: int, description: str) -> discord.Embed:
    return _base(
        title=f"📌  Channel Setup — Step {step}/{total}",
        description=(
            f"**Configuring: {step_name}**\n"
            f"{description}\n\n"
            "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
            "Select an existing channel, or click **Auto-Create** to let the bot create one."
        ),
        colour=Colours.PRIMARY,
    )


def setup_summary(config: dict, guild: discord.Guild) -> discord.Embed:
    embed = _base(
        title="✅  Setup Complete",
        description=(
            f"The ticket bot has been successfully configured for **{guild.name}**!\n\n"
            "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
            "The ticket panel has been sent to the configured channel."
        ),
        colour=Colours.SUCCESS,
        thumbnail_url=guild.icon.url if guild.icon else None,
    )

    roles = config.get("roles", {})
    role_lines = "\n".join(
        f"{StaffRole.EMOJIS.get(k, '•')}  **{StaffRole.LABELS.get(k, k)}**: <@&{v}>"
        for k, v in roles.items()
        if v
    )
    if role_lines:
        embed.add_field(name="👥  Staff Roles", value=role_lines, inline=False)

    channels = config.get("channels", {})
    ch_labels = {
        "ticket_panel": "🎫 Ticket Panel",
        "audit_log": "📜 Audit Logs",
    }
    ch_lines = "\n".join(
        f"{ch_labels.get(k, k)}: <#{v}>"
        for k, v in channels.items()
        if v
    )
    if ch_lines:
        embed.add_field(name="📌  Channels", value=ch_lines, inline=False)

    if cat_id := config.get("ticket_category_id"):
        embed.add_field(name="📂  Ticket Category", value=f"<#{cat_id}>", inline=False)

    embed.add_field(
        name="🚀  Next Steps",
        value=(
            "• Use `/srules` to post staff rules.\n"
            "• Staff can now claim tickets using the panel.\n"
            "• Use `/stats` to view team performance."
        ),
        inline=False,
    )
    return embed


# ── Closure & satisfaction embeds ─────────────────────────────────────────────

def ticket_closed(ticket: dict, closer: discord.Member | discord.User) -> discord.Embed:
    embed = _base(
        title="🔐  Ticket Closed",
        description=(
            f"Ticket **#{ticket['ticket_id']:04d}** has been closed.\n\n"
            "A transcript has been generated and stored for reference.\n"
            "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
        ),
        colour=Colours.DANGER,
    )
    embed.add_field(name="🔒  Closed By", value=closer.mention, inline=True)
    embed.add_field(
        name="🕐  Closed At",
        value=f"<t:{int(_now().timestamp())}:F>",
        inline=True,
    )
    return embed


def satisfaction_prompt(ticket: dict) -> discord.Embed:
    embed = _base(
        title="⭐  How did we do?",
        description=(
            f"Thank you for contacting **{cfg.COMPANY_NAME}** support!\n\n"
            f"Ticket **#{ticket['ticket_id']:04d}** has been resolved.\n"
            "We'd love to hear about your experience — please rate your support below.\n\n"
            "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
        ),
        colour=Colours.GOLD,
    )
    embed.add_field(
        name="📊  Your feedback matters",
        value="Your rating helps us improve our service and recognise great staff.",
        inline=False,
    )
    return embed


def satisfaction_received(rating: int, feedback: str = "") -> discord.Embed:
    stars = "⭐" * rating + "☆" * (5 - rating)
    embed = _base(
        title="🙏  Thank You for Your Feedback!",
        description=(
            f"You rated your experience: **{stars}** ({rating}/5)\n\n"
            + (f"*\"{feedback}\"*\n\n" if feedback else "")
            + f"We appreciate your time. Visit us again at {cfg.WEBSITE_URL}"
        ),
        colour=Colours.SUCCESS,
    )
    return embed


# ── Staff performance embeds ───────────────────────────────────────────────────

def staff_stats(member: discord.Member | discord.User, stats: dict) -> discord.Embed:
    avg_first = stats.get("avg_first_response_minutes", 0)
    avg_res = stats.get("avg_resolution_minutes", 0)
    sat = stats.get("satisfaction_avg", 0)
    sat_stars = "⭐" * round(sat) if sat else "N/A"

    embed = _base(
        title=f"📊  Staff Statistics — {member.display_name}",
        colour=Colours.PRIMARY,
        thumbnail_url=member.display_avatar.url,
    )
    embed.add_field(name="🎫  Tickets Claimed", value=str(stats.get("tickets_claimed", 0)), inline=True)
    embed.add_field(name="✅  Tickets Resolved", value=str(stats.get("tickets_resolved", 0)), inline=True)
    embed.add_field(name="🔁  Active Tickets", value=str(stats.get("active_tickets", 0)), inline=True)
    embed.add_field(name="⏱️  Avg First Response", value=f"{avg_first:.0f} min", inline=True)
    embed.add_field(name="⏱️  Avg Resolution", value=f"{avg_res:.0f} min", inline=True)
    embed.add_field(name="⭐  Avg Satisfaction", value=sat_stars, inline=True)
    embed.add_field(name="🔀  Transfers Initiated", value=str(stats.get("transfers_initiated", 0)), inline=True)
    embed.add_field(name="✔️  Transfers Accepted", value=str(stats.get("transfers_accepted", 0)), inline=True)
    embed.add_field(name="🔔  Reminders Sent", value=str(stats.get("reminders_sent", 0)), inline=True)
    return embed


def leaderboard(entries: list[dict], guild: discord.Guild) -> discord.Embed:
    embed = _base(
        title=f"🏆  Support Leaderboard — {guild.name}",
        description="Top performing staff members this month.\n━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━",
        colour=Colours.GOLD,
        thumbnail_url=guild.icon.url if guild.icon else None,
    )
    medals = ["🥇", "🥈", "🥉"]
    for i, entry in enumerate(entries[:10]):
        medal = medals[i] if i < 3 else f"`{i+1}.`"
        name = entry.get("display_name", "Unknown")
        resolved = entry.get("tickets_resolved", 0)
        sat = entry.get("satisfaction_avg", 0)
        sat_str = f"⭐ {sat:.1f}" if sat else "N/A"
        embed.add_field(
            name=f"{medal}  {name}",
            value=f"Resolved: **{resolved}** | Satisfaction: {sat_str}",
            inline=False,
        )
    if not entries:
        embed.add_field(name="No Data", value="No staff statistics recorded yet.", inline=False)
    return embed


# ── Audit log embed ───────────────────────────────────────────────────────────

def audit_event(
    event_type: str,
    description: str,
    actor: Optional[discord.Member | discord.User] = None,
    ticket_id: Optional[int] = None,
    extra_fields: Optional[list[tuple[str, str, bool]]] = None,
    colour: int = Colours.NEUTRAL,
) -> discord.Embed:
    title_map = {
        "ticket_create": "🎫  Ticket Created",
        "ticket_claim": "🎯  Ticket Claimed",
        "ticket_close": "🔐  Ticket Closed",
        "ticket_delete": "🗑️  Ticket Deleted",
        "ticket_rename": "✏️  Ticket Renamed",
        "priority_change": "🔼  Priority Changed",
        "user_added": "➕  User Added",
        "user_removed": "➖  User Removed",
        "staff_transfer_request": "🔀  Transfer Requested",
        "staff_transfer_accept": "✅  Transfer Accepted",
        "staff_transfer_reject": "❌  Transfer Rejected",
        "escalation_triggered": "🚨  Escalation Triggered",
        "reminder_sent": "🔔  Reminder Sent",
        "transcript_generated": "📄  Transcript Generated",
        "satisfaction_submitted": "⭐  Review Submitted",
        "config_changed": "⚙️  Config Changed",
        "setup_completed": "✅  Setup Completed",
        "bot_error": "💥  Bot Error",
        "unclaimed_auto_close": "⏰  Auto-Closed (Unclaimed)",
    }
    title = title_map.get(event_type, f"📋  {event_type.replace('_', ' ').title()}")

    embed = _base(title=title, description=description, colour=colour)
    if actor:
        embed.add_field(name="👤  Actor", value=actor.mention, inline=True)
    if ticket_id is not None:
        embed.add_field(name="🆔  Ticket", value=f"`#{ticket_id:04d}`", inline=True)
    for f_name, f_value, f_inline in (extra_fields or []):
        embed.add_field(name=f_name, value=f_value, inline=f_inline)
    return embed


# ── Escalation embed ──────────────────────────────────────────────────────────

def escalation_alert(ticket: dict, reason: str) -> discord.Embed:
    embed = _base(
        title="🚨  Escalation Alert",
        description=(
            f"Ticket **#{ticket['ticket_id']:04d}** requires immediate attention.\n\n"
            f"**Reason:** {reason}\n\n"
            "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
        ),
        colour=Colours.DANGER,
    )
    embed.add_field(name="📂  Category", value=TicketCategory.get(ticket.get("category", "general"))["label"], inline=True)
    embed.add_field(name="🎯  Priority", value=Priority.LABELS.get(ticket.get("priority", Priority.NORMAL), ""), inline=True)
    embed.add_field(
        name="🕐  Created",
        value=f"<t:{int(ticket['created_at'].timestamp())}:R>",
        inline=True,
    )
    embed.add_field(
        name="⚡  Action Required",
        value="Senior staff or administrators must review this ticket immediately.",
        inline=False,
    )
    return embed


# ── Transfer embeds ───────────────────────────────────────────────────────────

def transfer_request(ticket: dict, requester: discord.Member) -> discord.Embed:
    embed = _base(
        title="🔀  Transfer Request",
        description=(
            f"{requester.mention} is requesting to transfer **Ticket #{ticket['ticket_id']:04d}**.\n\n"
            "An eligible staff member can accept ownership using the button below."
        ),
        colour=Colours.WARNING,
    )
    return embed


# ── Reminder embed ────────────────────────────────────────────────────────────

def reminder_dm(ticket: dict, custom_message: str = "") -> discord.Embed:
    embed = _base(
        title="🔔  Support Reminder",
        description=(
            f"This is a friendly reminder regarding your open support ticket **#{ticket['ticket_id']:04d}**.\n\n"
            + (f"*{custom_message}*\n\n" if custom_message else "")
            + "Our team is working to assist you. Please ensure your ticket channel is up to date with any additional information."
        ),
        colour=Colours.INFO,
    )
    embed.add_field(
        name="📂  Category",
        value=TicketCategory.get(ticket.get("category", "general"))["label"],
        inline=True,
    )
    embed.add_field(
        name="🔵  Status",
        value=TicketStatus.LABELS.get(ticket.get("status", TicketStatus.OPEN), ""),
        inline=True,
    )
    embed.set_footer(text=f"{cfg.COMPANY_NAME} • Support System")
    return embed


# ── Staff rules embed ─────────────────────────────────────────────────────────

def staff_rules(rules_sections: list[dict]) -> discord.Embed:
    embed = _base(
        title=f"📋  {cfg.COMPANY_NAME} — Staff Support Rules",
        description=(
            "All support staff are required to read, understand, and adhere to these rules.\n"
            "Violations may result in removal from the support team.\n"
            "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
        ),
        colour=Colours.PRIMARY,
    )
    for section in rules_sections:
        lines = "\n".join(f"• {rule}" for rule in section.get("rules", []))
        embed.add_field(name=section["title"], value=lines or "No rules defined.", inline=False)
    embed.add_field(
        name="✍️  Acknowledgement",
        value=(
            "By remaining a member of the support team, you agree to uphold these standards.\n"
            f"Questions? Contact a Senior Administrator or Owner."
        ),
        inline=False,
    )
    return embed


# ── Unclaimed auto-close embeds ────────────────────────────────────────────────

def unclaimed_customer_notice(ticket: dict) -> discord.Embed:
    embed = _base(
        title="⏰  Ticket Automatically Closed",
        description=(
            f"Your support ticket **#{ticket['ticket_id']:04d}** has been automatically closed "
            "because no staff member was available to claim it within the configured time window.\n\n"
            "We sincerely apologise for the inconvenience."
        ),
        colour=Colours.WARNING,
    )
    embed.add_field(
        name="🔄  What to do next",
        value=(
            f"• Open a new ticket when you are ready.\n"
            f"• For urgent matters, email us at `{cfg.SUPPORT_EMAIL}`.\n"
            f"• Visit our website: {cfg.WEBSITE_URL}"
        ),
        inline=False,
    )
    return embed


# ── Note embeds ───────────────────────────────────────────────────────────────

def internal_notes(notes: list[dict], ticket_id: int) -> discord.Embed:
    embed = _base(
        title=f"📝  Internal Notes — Ticket #{ticket_id:04d}",
        description="These notes are **visible to staff only** and will not be shared with the customer.\n━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━",
        colour=Colours.NEUTRAL,
    )
    if not notes:
        embed.add_field(name="No Notes", value="No internal notes have been added yet.", inline=False)
    else:
        for i, note in enumerate(notes[-10:], 1):  # Show last 10
            ts = note.get("created_at")
            ts_str = f"<t:{int(ts.timestamp())}:R>" if ts else ""
            embed.add_field(
                name=f"Note #{i} — <@{note['author_id']}> {ts_str}",
                value=note.get("content", "")[:512],
                inline=False,
            )
    return embed
