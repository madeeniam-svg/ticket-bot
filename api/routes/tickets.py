"""
FastAPI routes for ticket data — used by the future dashboard.
"""

from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from motor.motor_asyncio import AsyncIOMotorDatabase

from api.dependencies import get_db
from api.schemas.models import TicketOut, PaginatedResponse

router = APIRouter(prefix="/tickets", tags=["Tickets"])


@router.get("/{guild_id}", response_model=PaginatedResponse)
async def list_tickets(
    guild_id: int,
    status: Optional[str] = Query(None),
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> dict:
    query: dict = {"guild_id": guild_id}
    if status:
        query["status"] = status

    skip = (page - 1) * per_page
    cursor = db["tickets"].find(query).sort("created_at", -1).skip(skip).limit(per_page)
    items = await cursor.to_list(length=per_page)
    total = await db["tickets"].count_documents(query)

    return {
        "items": [_serialize(t) for t in items],
        "total": total,
        "page": page,
        "per_page": per_page,
    }


@router.get("/{guild_id}/{ticket_id}")
async def get_ticket(
    guild_id: int,
    ticket_id: int,
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> dict:
    doc = await db["tickets"].find_one({"guild_id": guild_id, "ticket_id": ticket_id})
    if not doc:
        raise HTTPException(status_code=404, detail="Ticket not found")
    return _serialize(doc)


def _serialize(doc: dict) -> dict:
    doc.pop("_id", None)
    return doc
