"""
FastAPI dependency injection utilities.
"""

from __future__ import annotations

from fastapi import Request
from motor.motor_asyncio import AsyncIOMotorDatabase


async def get_db(request: Request) -> AsyncIOMotorDatabase:
    """Dependency that returns the MongoDB database handle from app state."""
    return request.app.state.db
