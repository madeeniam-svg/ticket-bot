"""
Data models (typed dicts / dataclasses) for all database documents.
These are the canonical schemas used across repositories and services.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Optional, Any


def _now() -> datetime:
    return datetime.now(tz=timezone.utc)


# ── Guild configuration ───────────────────────────────────────────────────────

@dataclass
class GuildConfig:
    guild_id: int
    roles: dict[str, Optional[int]] = field(default_factory=dict)          # StaffRole → discord role id
    channels: dict[str, Optional[int]] = field(default_factory=dict)       # name → channel id
    ticket_category_id: Optional[int] = None
    setup_complete: bool = False
    staff_rules: list[dict] = field(default_factory=list)
    settings: dict[str, Any] = field(default_factory=dict)
    created_at: datetime = field(default_factory=_now)
    updated_at: datetime = field(default_factory=_now)

    def to_dict(self) -> dict:
        return {
            "guild_id": self.guild_id,
            "roles": self.roles,
            "channels": self.channels,
            "ticket_category_id": self.ticket_category_id,
            "setup_complete": self.setup_complete,
            "staff_rules": self.staff_rules,
            "settings": self.settings,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }

    @classmethod
    def from_dict(cls, d: dict) -> "GuildConfig":
        return cls(
            guild_id=d["guild_id"],
            roles=d.get("roles", {}),
            channels=d.get("channels", {}),
            ticket_category_id=d.get("ticket_category_id"),
            setup_complete=d.get("setup_complete", False),
            staff_rules=d.get("staff_rules", []),
            settings=d.get("settings", {}),
            created_at=d.get("created_at", _now()),
            updated_at=d.get("updated_at", _now()),
        )


# ── Ticket ────────────────────────────────────────────────────────────────────

@dataclass
class Ticket:
    guild_id: int
    ticket_id: int
    channel_id: Optional[int]
    creator_id: int
    category: str
    priority: str
    status: str
    modal_answers: dict[str, str] = field(default_factory=dict)
    claimer_id: Optional[int] = None
    claimed_at: Optional[datetime] = None
    closed_at: Optional[datetime] = None
    closed_by: Optional[int] = None
    transcript_path: Optional[str] = None
    escalated: bool = False
    escalated_at: Optional[datetime] = None
    transfer_pending: bool = False
    transfer_from_id: Optional[int] = None
    users_added: list[int] = field(default_factory=list)
    notes: list[dict] = field(default_factory=list)
    last_staff_message_at: Optional[datetime] = None
    reminder_count: int = 0
    created_at: datetime = field(default_factory=_now)

    def to_dict(self) -> dict:
        return {
            "guild_id": self.guild_id,
            "ticket_id": self.ticket_id,
            "channel_id": self.channel_id,
            "creator_id": self.creator_id,
            "category": self.category,
            "priority": self.priority,
            "status": self.status,
            "modal_answers": self.modal_answers,
            "claimer_id": self.claimer_id,
            "claimed_at": self.claimed_at,
            "closed_at": self.closed_at,
            "closed_by": self.closed_by,
            "transcript_path": self.transcript_path,
            "escalated": self.escalated,
            "escalated_at": self.escalated_at,
            "transfer_pending": self.transfer_pending,
            "transfer_from_id": self.transfer_from_id,
            "users_added": self.users_added,
            "notes": self.notes,
            "last_staff_message_at": self.last_staff_message_at,
            "reminder_count": self.reminder_count,
            "created_at": self.created_at,
        }

    @classmethod
    def from_dict(cls, d: dict) -> "Ticket":
        return cls(
            guild_id=d["guild_id"],
            ticket_id=d["ticket_id"],
            channel_id=d.get("channel_id"),
            creator_id=d["creator_id"],
            category=d.get("category", "general"),
            priority=d.get("priority", "normal"),
            status=d.get("status", "open"),
            modal_answers=d.get("modal_answers", {}),
            claimer_id=d.get("claimer_id"),
            claimed_at=d.get("claimed_at"),
            closed_at=d.get("closed_at"),
            closed_by=d.get("closed_by"),
            transcript_path=d.get("transcript_path"),
            escalated=d.get("escalated", False),
            escalated_at=d.get("escalated_at"),
            transfer_pending=d.get("transfer_pending", False),
            transfer_from_id=d.get("transfer_from_id"),
            users_added=d.get("users_added", []),
            notes=d.get("notes", []),
            last_staff_message_at=d.get("last_staff_message_at"),
            reminder_count=d.get("reminder_count", 0),
            created_at=d.get("created_at", _now()),
        )


# ── Staff statistics ──────────────────────────────────────────────────────────

@dataclass
class StaffStats:
    guild_id: int
    user_id: int
    display_name: str = ""
    tickets_claimed: int = 0
    tickets_resolved: int = 0
    active_tickets: int = 0
    total_first_response_minutes: float = 0.0
    total_resolution_minutes: float = 0.0
    first_response_count: int = 0
    resolution_count: int = 0
    transfers_initiated: int = 0
    transfers_accepted: int = 0
    reminders_sent: int = 0
    satisfaction_total: float = 0.0
    satisfaction_count: int = 0
    created_at: datetime = field(default_factory=_now)
    updated_at: datetime = field(default_factory=_now)

    @property
    def avg_first_response_minutes(self) -> float:
        if self.first_response_count == 0:
            return 0.0
        return self.total_first_response_minutes / self.first_response_count

    @property
    def avg_resolution_minutes(self) -> float:
        if self.resolution_count == 0:
            return 0.0
        return self.total_resolution_minutes / self.resolution_count

    @property
    def satisfaction_avg(self) -> float:
        if self.satisfaction_count == 0:
            return 0.0
        return self.satisfaction_total / self.satisfaction_count

    def to_dict(self) -> dict:
        return {
            "guild_id": self.guild_id,
            "user_id": self.user_id,
            "display_name": self.display_name,
            "tickets_claimed": self.tickets_claimed,
            "tickets_resolved": self.tickets_resolved,
            "active_tickets": self.active_tickets,
            "total_first_response_minutes": self.total_first_response_minutes,
            "total_resolution_minutes": self.total_resolution_minutes,
            "first_response_count": self.first_response_count,
            "resolution_count": self.resolution_count,
            "transfers_initiated": self.transfers_initiated,
            "transfers_accepted": self.transfers_accepted,
            "reminders_sent": self.reminders_sent,
            "satisfaction_total": self.satisfaction_total,
            "satisfaction_count": self.satisfaction_count,
            "avg_first_response_minutes": self.avg_first_response_minutes,
            "avg_resolution_minutes": self.avg_resolution_minutes,
            "satisfaction_avg": self.satisfaction_avg,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }

    @classmethod
    def from_dict(cls, d: dict) -> "StaffStats":
        s = cls(
            guild_id=d["guild_id"],
            user_id=d["user_id"],
            display_name=d.get("display_name", ""),
            tickets_claimed=d.get("tickets_claimed", 0),
            tickets_resolved=d.get("tickets_resolved", 0),
            active_tickets=d.get("active_tickets", 0),
            total_first_response_minutes=d.get("total_first_response_minutes", 0.0),
            total_resolution_minutes=d.get("total_resolution_minutes", 0.0),
            first_response_count=d.get("first_response_count", 0),
            resolution_count=d.get("resolution_count", 0),
            transfers_initiated=d.get("transfers_initiated", 0),
            transfers_accepted=d.get("transfers_accepted", 0),
            reminders_sent=d.get("reminders_sent", 0),
            satisfaction_total=d.get("satisfaction_total", 0.0),
            satisfaction_count=d.get("satisfaction_count", 0),
            created_at=d.get("created_at", _now()),
            updated_at=d.get("updated_at", _now()),
        )
        return s


# ── Audit log entry ───────────────────────────────────────────────────────────

@dataclass
class AuditLog:
    guild_id: int
    event_type: str
    description: str
    actor_id: Optional[int] = None
    ticket_id: Optional[int] = None
    target_id: Optional[int] = None
    metadata: dict[str, Any] = field(default_factory=dict)
    created_at: datetime = field(default_factory=_now)

    def to_dict(self) -> dict:
        return {
            "guild_id": self.guild_id,
            "event_type": self.event_type,
            "description": self.description,
            "actor_id": self.actor_id,
            "ticket_id": self.ticket_id,
            "target_id": self.target_id,
            "metadata": self.metadata,
            "created_at": self.created_at,
        }


# ── Satisfaction survey ───────────────────────────────────────────────────────

@dataclass
class Satisfaction:
    guild_id: int
    ticket_id: int
    creator_id: int
    staff_id: Optional[int]
    rating: int           # 1–5
    feedback: str = ""
    created_at: datetime = field(default_factory=_now)

    def to_dict(self) -> dict:
        return {
            "guild_id": self.guild_id,
            "ticket_id": self.ticket_id,
            "creator_id": self.creator_id,
            "staff_id": self.staff_id,
            "rating": self.rating,
            "feedback": self.feedback,
            "created_at": self.created_at,
        }
