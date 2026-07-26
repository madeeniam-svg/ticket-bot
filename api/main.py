"""
FastAPI application — REST API for the ticket bot dashboard.
Provides read/write access to ticket data, staff stats, and configuration.
"""

from __future__ import annotations

import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from bot.config import get_config
from bot.database.connection import init_mongo, close_connections
from bot.utils.logger import configure_logging, get_logger
from api.routes import tickets, staff, guilds

cfg = get_config()
configure_logging(level=cfg.LOG_LEVEL)
log = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Handle application startup and shutdown."""
    log.info("API starting up")
    db = await init_mongo()
    app.state.db = db
    yield
    log.info("API shutting down")
    await close_connections()


app = FastAPI(
    title=f"{cfg.COMPANY_NAME} Ticket Bot API",
    description="REST API for the Discord ticket bot dashboard. Provides access to tickets, staff statistics, and guild configuration.",
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
)

# ── CORS ──────────────────────────────────────────────────────────────────────

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Restrict in production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Routers ───────────────────────────────────────────────────────────────────

app.include_router(tickets.router)
app.include_router(staff.router)
app.include_router(guilds.router)


@app.get("/health", tags=["System"])
async def health() -> dict:
    return {"status": "ok", "service": "ticket-bot-api"}
