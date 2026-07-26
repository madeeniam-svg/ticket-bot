"""
Pydantic models for the FastAPI dashboard API.
"""

from __future__ import annotations

from datetime import datetime
from typing import Optional, Any

from pydantic import BaseModel, Field


class TicketOut(BaseModel):
    ticket_id: int
    guild_id: int
    channel_id: Optional[int]
    creator_id: int
    category: str
    priority: str
    status: str
    claimer_id: Optional[int]
    created_at: datetime
    closed_at: Optional[datetime]
    transcript_path: Optional[str]
    escalated: bool

    class Config:
        from_attributes = True


class StaffStatsOut(BaseModel):
    user_id: int
    display_name: str
    tickets_claimed: int
    tickets_resolved: int
    active_tickets: int
    avg_first_response_minutes: float
    avg_resolution_minutes: float
    satisfaction_avg: float
    reminders_sent: int
    transfers_initiated: int
    transfers_accepted: int


class GuildConfigOut(BaseModel):
    guild_id: int
    roles: dict[str, Optional[int]]
    channels: dict[str, Optional[int]]
    ticket_category_id: Optional[int]
    setup_complete: bool
    created_at: datetime


class AuditLogOut(BaseModel):
    event_type: str
    description: str
    actor_id: Optional[int]
    ticket_id: Optional[int]
    created_at: datetime
    metadata: dict[str, Any]


class PaginatedResponse(BaseModel):
    items: list[Any]
    total: int
    page: int
    per_page: int
