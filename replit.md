# Discord Ticket Bot

An enterprise-grade Discord support ticket system built for VPS hosting companies.

## Stack
- **Python 3.12+** with **Pycord 2.6.1** (discord.py fork)
- **MongoDB** via Motor (async) — all persistent storage
- **Redis** via aioredis — caching and cooldowns
- **FastAPI** — REST API for future dashboard
- **Structlog** — structured, production-ready logging
- **Docker** — full `docker-compose.yml` included

## Quick Start

### 1. Configure
```bash
cp .env.example .env
# Edit .env: DISCORD_TOKEN, APPLICATION_ID, MONGODB_URI, etc.
```

### 2. Install
```bash
pip install -r requirements.txt
```

### 3. Run
```bash
python main.py        # Bot only
python main.py api    # FastAPI API only
python main.py both   # Both (dev only)
```

### 4. Docker (recommended for production)
```bash
cd docker && docker-compose up -d
```

## Module Structure

```
discord-ticket-bot/
├── main.py                    # Entry point
├── requirements.txt
├── .env.example
├── bot/
│   ├── config.py              # All constants, colours, priorities, categories
│   ├── main.py                # Bot + cog loader
│   ├── commands/              # Slash commands
│   │   ├── setup.py           # /tsetup, /tconfig
│   │   ├── tickets.py         # /panel, /ticketinfo, /adduser, /removeuser
│   │   ├── staff.py           # /stats, /leaderboard, /reminder, /audit
│   │   ├── admin.py           # /override, /forceclose, /setpriority
│   │   └── rules.py           # /srules
│   ├── views/                 # discord.ui.View subclasses
│   │   ├── ticket_views.py    # TicketControlView (Claim/Close/Actions)
│   │   ├── setup_views.py     # SetupWizardView
│   │   ├── staff_views.py     # TicketPanelView, TransferAcceptView
│   │   └── satisfaction_views.py
│   ├── modals/                # discord.ui.Modal subclasses
│   │   ├── ticket_modals.py   # 7 category-specific creation modals
│   │   ├── setup_modals.py
│   │   └── staff_modals.py
│   ├── services/              # Business logic
│   │   ├── ticket_service.py  # Create/claim/close/transfer/notes
│   │   ├── staff_service.py   # Performance statistics
│   │   ├── audit_service.py   # DB + channel logging
│   │   ├── transcript_service.py  # HTML transcript generation
│   │   └── escalation_service.py  # SLA monitor + unclaimed auto-close
│   ├── database/
│   │   ├── connection.py      # Motor/Redis init + index creation
│   │   ├── models.py          # GuildConfig, Ticket, StaffStats, etc.
│   │   └── repositories/      # Data access layer
│   ├── events/
│   │   ├── on_ready.py        # DB init, background services, presence
│   │   └── on_message.py      # Staff SLA tracking + error handler
│   └── utils/
│       ├── embeds.py          # All embed factory functions
│       ├── permissions.py     # Role hierarchy checks
│       ├── formatters.py      # Sanitisation, formatting utilities
│       └── logger.py          # Structlog configuration
├── api/
│   ├── main.py                # FastAPI app with lifespan
│   ├── dependencies.py        # DB dependency injection
│   ├── routes/                # /tickets, /staff, /guilds
│   └── schemas/models.py      # Pydantic response models
└── docker/
    ├── Dockerfile
    └── docker-compose.yml     # mongo + redis + bot + api
```

## Architecture Decisions
- **Repository pattern**: All DB access goes through repository classes (TicketRepository, GuildRepository, etc.) — services never touch raw collections
- **Service layer**: Business logic is in services, not in views/commands — commands/views call services, services call repos
- **Modular cogs**: Each command group is its own Pycord Cog loaded at startup
- **Single embed factory**: `bot/utils/embeds.py` is the ONLY place that creates embeds — ensures visual consistency
- **Background tasks**: EscalationService and UnclaimedTicketService run as asyncio tasks, not discord tasks, for reliability
- **Persistent views**: TicketControlView uses `timeout=None` so buttons survive bot restarts (Discord handles button state)

## User Preferences
- Enterprise-grade, production-ready quality throughout
- VPS hosting company branding via environment variables (COMPANY_NAME, SUPPORT_EMAIL, WEBSITE_URL)
- All staff-only info sent ephemerally to prevent customer visibility
- Every interaction audited to DB + Discord channel
