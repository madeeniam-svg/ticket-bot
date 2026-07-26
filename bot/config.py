"""
Configuration module for the Discord Ticket Bot.
All settings are loaded from environment variables with sensible defaults.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Optional


@dataclass(frozen=True)
class BotConfig:
    """Core bot configuration."""

    # Discord
    DISCORD_TOKEN: str = field(default_factory=lambda: os.environ["DISCORD_TOKEN"])
    APPLICATION_ID: int = field(default_factory=lambda: int(os.environ["APPLICATION_ID"]))

    # MongoDB
    MONGODB_URI: str = field(default_factory=lambda: os.environ.get("MONGODB_URI", "mongodb://localhost:27017"))
    MONGODB_DB: str = field(default_factory=lambda: os.environ.get("MONGODB_DB", "ticketbot"))

    # Redis
    REDIS_URL: str = field(default_factory=lambda: os.environ.get("REDIS_URL", "redis://localhost:6379"))
    REDIS_PREFIX: str = "ticketbot:"

    # FastAPI
    API_HOST: str = field(default_factory=lambda: os.environ.get("API_HOST", "0.0.0.0"))
    API_PORT: int = field(default_factory=lambda: int(os.environ.get("API_PORT", "8000")))
    API_SECRET_KEY: str = field(default_factory=lambda: os.environ.get("API_SECRET_KEY", "change-me-in-production"))

    # Bot behaviour
    BOT_PREFIX: str = "!"
    UNCLAIMED_TICKET_HOURS: int = 12
    TRANSCRIPT_STORAGE: str = field(default_factory=lambda: os.environ.get("TRANSCRIPT_STORAGE", "local"))
    TRANSCRIPT_DIR: str = field(default_factory=lambda: os.environ.get("TRANSCRIPT_DIR", "transcripts/output"))

    # Escalation response targets (minutes) per priority
    ESCALATION_LOW_MINUTES: int = 1440       # 24 h
    ESCALATION_NORMAL_MINUTES: int = 720     # 12 h
    ESCALATION_HIGH_MINUTES: int = 240       # 4 h
    ESCALATION_URGENT_MINUTES: int = 60      # 1 h
    ESCALATION_CRITICAL_MINUTES: int = 20   # 20 min

    # Cooldowns (seconds)
    COMMAND_COOLDOWN: int = 5
    REMINDER_COOLDOWN: int = 3600

    # Logging
    LOG_LEVEL: str = field(default_factory=lambda: os.environ.get("LOG_LEVEL", "INFO"))
    LOG_FILE: Optional[str] = field(default_factory=lambda: os.environ.get("LOG_FILE"))

    # Bot branding
    BOT_NAME: str = "Support Bot"
    COMPANY_NAME: str = field(default_factory=lambda: os.environ.get("COMPANY_NAME", "VPS Hosting Co."))
    SUPPORT_EMAIL: str = field(default_factory=lambda: os.environ.get("SUPPORT_EMAIL", "support@example.com"))
    WEBSITE_URL: str = field(default_factory=lambda: os.environ.get("WEBSITE_URL", "https://example.com"))

    def __post_init__(self) -> None:
        os.makedirs(self.TRANSCRIPT_DIR, exist_ok=True)


# ── Colour palette ────────────────────────────────────────────────────────────

class Colours:
    """Consistent embed colour palette used throughout the bot."""

    PRIMARY = 0x5865F2       # Discord blurple — main brand colour
    SUCCESS = 0x57F287       # Green — success / resolved
    WARNING = 0xFEE75C       # Yellow — warning / high priority
    DANGER = 0xED4245        # Red — error / critical
    INFO = 0x5865F2          # Blurple — informational
    NEUTRAL = 0x99AAB5       # Muted — neutral / low priority
    GOLD = 0xFFD700          # Gold — leaderboards / achievements

    # Priority colours
    PRIORITY_LOW = 0x99AAB5       # ⚪ Low
    PRIORITY_NORMAL = 0x5865F2   # 🔵 Normal
    PRIORITY_HIGH = 0xFEE75C     # 🟡 High
    PRIORITY_URGENT = 0xFF7518   # 🟠 Urgent
    PRIORITY_CRITICAL = 0xED4245 # 🔴 Critical

    # Category colours
    TECHNICAL = 0x5865F2
    BILLING = 0x57F287
    GENERAL = 0x99AAB5
    FEATURE = 0xFFD700
    BUG = 0xED4245
    REWARD = 0xFF7518
    PARTNERSHIP = 0xEB459E


# ── Priority definitions ───────────────────────────────────────────────────────

class Priority:
    """Ticket priority constants."""

    LOW = "low"
    NORMAL = "normal"
    HIGH = "high"
    URGENT = "urgent"
    CRITICAL = "critical"

    LABELS: dict[str, str] = {
        LOW: "⚪ Low",
        NORMAL: "🔵 Normal",
        HIGH: "🟡 High",
        URGENT: "🟠 Urgent",
        CRITICAL: "🔴 Critical",
    }

    COLOURS: dict[str, int] = {
        LOW: Colours.PRIORITY_LOW,
        NORMAL: Colours.PRIORITY_NORMAL,
        HIGH: Colours.PRIORITY_HIGH,
        URGENT: Colours.PRIORITY_URGENT,
        CRITICAL: Colours.PRIORITY_CRITICAL,
    }

    RESPONSE_MINUTES: dict[str, int] = {}  # Populated from BotConfig at runtime

    @classmethod
    def all(cls) -> list[str]:
        return [cls.LOW, cls.NORMAL, cls.HIGH, cls.URGENT, cls.CRITICAL]


# ── Ticket categories ─────────────────────────────────────────────────────────

class TicketCategory:
    """Ticket category definitions."""

    TECHNICAL = "technical"
    BILLING = "billing"
    GENERAL = "general"
    FEATURE = "feature"
    BUG = "bug"
    REWARD = "reward"
    PARTNERSHIP = "partnership"

    META: dict[str, dict] = {
        TECHNICAL: {
            "label": "🖥️ Technical Support",
            "emoji": "🖥️",
            "description": "Server issues, configuration help, and technical troubleshooting",
            "colour": Colours.TECHNICAL,
            "default_priority": Priority.NORMAL,
            "prefix": "tech",
        },
        BILLING: {
            "label": "💳 Billing & Payments",
            "emoji": "💳",
            "description": "Invoices, payments, refunds, and subscription management",
            "colour": Colours.BILLING,
            "default_priority": Priority.HIGH,
            "prefix": "billing",
        },
        GENERAL: {
            "label": "🌐 General Support",
            "emoji": "🌐",
            "description": "General questions and assistance",
            "colour": Colours.GENERAL,
            "default_priority": Priority.NORMAL,
            "prefix": "general",
        },
        FEATURE: {
            "label": "⭐ Feature Request",
            "emoji": "⭐",
            "description": "Suggest new features or improvements",
            "colour": Colours.FEATURE,
            "default_priority": Priority.LOW,
            "prefix": "feature",
        },
        BUG: {
            "label": "🐞 Bug Report",
            "emoji": "🐞",
            "description": "Report bugs or unexpected behaviour",
            "colour": Colours.BUG,
            "default_priority": Priority.HIGH,
            "prefix": "bug",
        },
        REWARD: {
            "label": "🎁 Claim Reward",
            "emoji": "🎁",
            "description": "Claim a reward, promotional credit, or referral bonus",
            "colour": Colours.REWARD,
            "default_priority": Priority.NORMAL,
            "prefix": "reward",
        },
        PARTNERSHIP: {
            "label": "🤝 Partnership/Business",
            "emoji": "🤝",
            "description": "Business partnerships, reseller enquiries, and collaborations",
            "colour": Colours.PARTNERSHIP,
            "default_priority": Priority.HIGH,
            "prefix": "partner",
        },
    }

    @classmethod
    def all(cls) -> list[str]:
        return list(cls.META.keys())

    @classmethod
    def get(cls, key: str) -> dict:
        return cls.META.get(key, cls.META[cls.GENERAL])


# ── Ticket status ─────────────────────────────────────────────────────────────

class TicketStatus:
    OPEN = "open"
    CLAIMED = "claimed"
    ESCALATED = "escalated"
    CLOSED = "closed"
    DELETED = "deleted"

    LABELS: dict[str, str] = {
        OPEN: "🟢 Open",
        CLAIMED: "🔵 Claimed",
        ESCALATED: "🟠 Escalated",
        CLOSED: "🔴 Closed",
        DELETED: "⚫ Deleted",
    }


# ── Role hierarchy ─────────────────────────────────────────────────────────────

class StaffRole:
    """Internal role hierarchy identifiers stored in guild config."""

    SUPPORT = "support"
    MODERATOR = "moderator"
    ADMINISTRATOR = "administrator"
    SENIOR_ADMIN = "senior_admin"
    OWNER = "owner"

    HIERARCHY: list[str] = [SUPPORT, MODERATOR, ADMINISTRATOR, SENIOR_ADMIN, OWNER]
    LABELS: dict[str, str] = {
        SUPPORT: "Support Team",
        MODERATOR: "Moderator",
        ADMINISTRATOR: "Administrator",
        SENIOR_ADMIN: "Senior Administrator",
        OWNER: "Owner",
    }
    EMOJIS: dict[str, str] = {
        SUPPORT: "🛡️",
        MODERATOR: "⚖️",
        ADMINISTRATOR: "👑",
        SENIOR_ADMIN: "🌟",
        OWNER: "🔱",
    }

    DEFAULT_PERMISSIONS: dict[str, int] = {
        # discord.Permissions value bitmasks
        SUPPORT: 0x0000000000000400,       # Read messages + basic
        MODERATOR: 0x000000000001F400,
        ADMINISTRATOR: 0x0000000000002008,
        SENIOR_ADMIN: 0x0000000000002008,
        OWNER: 0x0000000000000008,         # Administrator
    }


# ── Audit event types ─────────────────────────────────────────────────────────

class AuditEvent:
    # Ticket lifecycle
    TICKET_CREATE = "ticket_create"
    TICKET_CLAIM = "ticket_claim"
    TICKET_UNCLAIM = "ticket_unclaim"
    TICKET_CLOSE = "ticket_close"
    TICKET_DELETE = "ticket_delete"
    TICKET_RENAME = "ticket_rename"
    TICKET_REOPEN = "ticket_reopen"

    # Users
    USER_ADDED = "user_added"
    USER_REMOVED = "user_removed"

    # Priority
    PRIORITY_CHANGE = "priority_change"

    # Staff & transfers
    STAFF_TRANSFER_REQUEST = "staff_transfer_request"
    STAFF_TRANSFER_ACCEPT = "staff_transfer_accept"
    STAFF_TRANSFER_REJECT = "staff_transfer_reject"
    STAFF_OVERRIDE = "staff_override"

    # Reminders
    REMINDER_SENT = "reminder_sent"

    # Escalation
    ESCALATION_TRIGGERED = "escalation_triggered"
    ESCALATION_RESOLVED = "escalation_resolved"

    # Transcript
    TRANSCRIPT_GENERATED = "transcript_generated"

    # Satisfaction
    SATISFACTION_SUBMITTED = "satisfaction_submitted"

    # Notes
    NOTE_ADDED = "note_added"
    NOTE_DELETED = "note_deleted"

    # Config
    CONFIG_CHANGED = "config_changed"
    SETUP_COMPLETED = "setup_completed"

    # System
    PERMISSION_FAILURE = "permission_failure"
    BOT_ERROR = "bot_error"
    ADMIN_OVERRIDE = "admin_override"
    UNCLAIMED_AUTO_CLOSE = "unclaimed_auto_close"


# ── Staff rules defaults ───────────────────────────────────────────────────────

DEFAULT_STAFF_RULES: list[dict] = [
    {
        "title": "📋 General Conduct",
        "rules": [
            "Always greet customers professionally and courteously.",
            "Maintain a respectful, patient, and empathetic tone at all times.",
            "Never share customer information with unauthorised parties.",
            "Represent the company with integrity in every interaction.",
        ],
    },
    {
        "title": "⏱️ Response Standards",
        "rules": [
            "Claim tickets promptly — unclaimed tickets reflect poorly on the team.",
            "Provide an initial response within 15 minutes of claiming.",
            "Keep customers updated if resolving an issue takes longer than expected.",
            "Do not leave a ticket idle for more than 2 hours without an update.",
        ],
    },
    {
        "title": "🔼 Escalation Procedures",
        "rules": [
            "Escalate immediately if you cannot resolve an issue within your authority.",
            "Always inform the customer when escalating and provide an estimated response time.",
            "High-priority and above tickets must be escalated if unresolved within SLA targets.",
            "Document all steps taken before escalating.",
        ],
    },
    {
        "title": "🔒 Confidentiality",
        "rules": [
            "Never disclose internal tools, procedures, or staff information to customers.",
            "Ticket contents and customer data are strictly confidential.",
            "Audit logs, notes, and internal discussions must not be shared externally.",
        ],
    },
    {
        "title": "📊 Performance Expectations",
        "rules": [
            "Aim for a customer satisfaction score of 4.5 stars or higher.",
            "Review your performance metrics weekly using the /stats command.",
            "Participate in team briefings and training sessions as required.",
        ],
    },
    {
        "title": "⚠️ Prohibited Behaviour",
        "rules": [
            "Never argue with, demean, or disrespect a customer.",
            "Do not close tickets without a resolution or explanation.",
            "Do not transfer tickets unnecessarily or to avoid work.",
            "Violating these rules may result in removal from the support team.",
        ],
    },
]


# ── Singleton config instance ─────────────────────────────────────────────────

def get_config() -> BotConfig:
    """Return a cached BotConfig instance."""
    if not hasattr(get_config, "_instance"):
        get_config._instance = BotConfig()  # type: ignore[attr-defined]
    return get_config._instance  # type: ignore[attr-defined]
