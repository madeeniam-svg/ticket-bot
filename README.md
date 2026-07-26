# 🎫 Enterprise Discord Ticket Bot

> A fully custom, production-ready Discord support ticket system built for VPS hosting companies.

[![Python 3.12+](https://img.shields.io/badge/Python-3.12+-blue)](https://python.org)
[![Pycord](https://img.shields.io/badge/Pycord-2.6.1-5865F2)](https://pycord.dev)
[![MongoDB](https://img.shields.io/badge/MongoDB-Motor-47A248)](https://motor.readthedocs.io)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115-009688)](https://fastapi.tiangolo.com)

---

## ✨ Features

| Category | Feature |
|---|---|
| **Setup** | Interactive `/tsetup` wizard — roles, channels, categories auto-created |
| **Ticket Panel** | 7-category select menu with category-specific modals |
| **Staff Tools** | Claim, Close, and ⚙️ Actions menu (Rename, Add/Remove User, Priority, Transfer, Transcript, Delete, Notes) |
| **Priority System** | ⚪ Low → 🔴 Critical with per-priority SLA targets |
| **Escalation** | Automatic SLA monitoring with role pings for breaches |
| **Unclaimed Auto-Close** | 12-hour countdown with transcript + customer DM |
| **Transfers** | Request/Accept workflow with full audit trail |
| **Transcripts** | Rich HTML transcripts with avatars, embeds, attachments |
| **Satisfaction Surveys** | 1–5 ⭐ rating + feedback DM after closure |
| **Staff Statistics** | Performance metrics, leaderboard, analytics |
| **Audit Logs** | Every event logged to DB + Discord channel |
| **FastAPI** | REST API ready for a future dashboard |
| **Docker** | Full `docker-compose.yml` for one-command deployment |

---

## 🚀 Quick Start

### 1. Clone & Configure

```bash
git clone https://github.com/yourorg/discord-ticket-bot.git
cd discord-ticket-bot
cp .env.example .env
# Edit .env with your token, database URLs, and branding
```

### 2. Create a Discord Application

1. Go to [Discord Developer Portal](https://discord.com/developers/applications)
2. Create a new application → Bot
3. Copy the **Token** → `DISCORD_TOKEN` in `.env`
4. Copy the **Application ID** → `APPLICATION_ID` in `.env`
5. Under **Bot → Privileged Gateway Intents**, enable:
   - **Server Members Intent**
   - **Message Content Intent**
6. Under **OAuth2 → URL Generator**, select:
   - Scopes: `bot`, `applications.commands`
   - Bot Permissions: `Administrator` (or grant specific permissions)
7. Invite the bot to your server using the generated URL

### 3. Docker Deployment (Recommended)

```bash
cd docker
docker-compose up -d
```

This starts:
- `ticketbot-mongo` — MongoDB on port 27017
- `ticketbot-redis` — Redis on port 6379
- `ticketbot-bot` — The Discord bot
- `ticketbot-api` — FastAPI dashboard API on port 8000

### 4. Manual Installation

```bash
# Create virtual environment
python3.12 -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Start MongoDB and Redis (or use the Docker containers)
# ...

# Run the bot
python main.py

# Or run the API
python main.py api
```

---

## ⚙️ Configuration

All configuration is via environment variables. See `.env.example` for a full annotated reference.

| Variable | Required | Default | Description |
|---|---|---|---|
| `DISCORD_TOKEN` | ✅ | — | Discord bot token |
| `APPLICATION_ID` | ✅ | — | Discord application ID |
| `MONGODB_URI` | ✅ | `mongodb://localhost:27017` | MongoDB connection string |
| `MONGODB_DB` | | `ticketbot` | Database name |
| `REDIS_URL` | | `redis://localhost:6379` | Redis connection string |
| `COMPANY_NAME` | | `VPS Hosting Co.` | Company name in embeds |
| `SUPPORT_EMAIL` | | `support@example.com` | Shown in ticket panel |
| `WEBSITE_URL` | | `https://example.com` | Shown in ticket panel |
| `UNCLAIMED_TICKET_HOURS` | | `12` | Hours before auto-close |
| `LOG_LEVEL` | | `INFO` | Log level |

---

## 🗂️ Project Structure

```
discord-ticket-bot/
├── main.py                    # Entry point (bot / api / both)
├── requirements.txt
├── .env.example
├── bot/
│   ├── config.py              # All configuration, constants, colour palette
│   ├── main.py                # Bot instantiation and cog loading
│   ├── commands/
│   │   ├── setup.py           # /tsetup, /tconfig
│   │   ├── tickets.py         # /panel, /ticketinfo, /adduser, /removeuser, /opencount
│   │   ├── staff.py           # /stats, /leaderboard, /reminder, /audit, /mytickets
│   │   ├── admin.py           # /override, /forceclose, /setpriority, /tickets
│   │   └── rules.py           # /srules, /setrules
│   ├── views/
│   │   ├── ticket_views.py    # TicketControlView (Claim, Close, Actions select)
│   │   ├── setup_views.py     # SetupWizardView and all setup step components
│   │   ├── staff_views.py     # TransferAcceptView, TicketPanelView
│   │   └── satisfaction_views.py # Star rating buttons
│   ├── modals/
│   │   ├── ticket_modals.py   # Category-specific ticket creation modals
│   │   ├── setup_modals.py    # Channel/category name input modals
│   │   └── staff_modals.py    # Note, rename, reminder, satisfaction feedback modals
│   ├── services/
│   │   ├── ticket_service.py  # Core ticket lifecycle business logic
│   │   ├── staff_service.py   # Staff statistics tracking
│   │   ├── audit_service.py   # Audit logging (DB + Discord channel)
│   │   ├── transcript_service.py  # HTML transcript generation
│   │   └── escalation_service.py  # SLA monitoring + unclaimed auto-close
│   ├── database/
│   │   ├── connection.py      # Motor + Redis connection management
│   │   ├── models.py          # GuildConfig, Ticket, StaffStats, AuditLog, Satisfaction
│   │   └── repositories/
│   │       ├── guild_repo.py
│   │       ├── ticket_repo.py
│   │       ├── staff_repo.py
│   │       └── audit_repo.py
│   ├── events/
│   │   ├── on_ready.py        # DB init, background services, presence
│   │   └── on_message.py      # Staff message tracking + global error handler
│   └── utils/
│       ├── embeds.py          # All embed factory functions (central styling)
│       ├── permissions.py     # Role hierarchy permission checks
│       ├── formatters.py      # Channel names, durations, sanitisation
│       └── logger.py          # Structlog configuration
├── api/
│   ├── main.py                # FastAPI app
│   ├── dependencies.py        # Dependency injection
│   ├── routes/
│   │   ├── tickets.py         # GET /tickets/{guild_id}
│   │   ├── staff.py           # GET /staff/{guild_id}/leaderboard
│   │   └── guilds.py          # GET /guilds/{guild_id}
│   └── schemas/
│       └── models.py          # Pydantic response models
├── docker/
│   ├── Dockerfile
│   └── docker-compose.yml
└── transcripts/
    └── output/                # Generated HTML transcripts saved here
```

---

## 🎯 Bot Commands

### Setup
| Command | Permission | Description |
|---|---|---|
| `/tsetup` | Admin | Launch interactive setup wizard |
| `/tconfig` | Admin | View current configuration |

### Tickets
| Command | Permission | Description |
|---|---|---|
| `/panel` | Admin | (Re)post ticket panel in configured channel |
| `/ticketinfo` | Staff | View current ticket details |
| `/adduser @user` | Staff | Add user to current ticket |
| `/removeuser @user` | Staff | Remove user from current ticket |
| `/opencount` | Staff | Count currently open tickets |

### Staff
| Command | Permission | Description |
|---|---|---|
| `/stats [@member]` | Staff | View performance statistics |
| `/leaderboard` | Staff | View support team leaderboard |
| `/reminder #channel` | Staff | Send DM reminder to ticket creator |
| `/audit` | Admin | Search audit logs |
| `/mytickets` | Staff | List your active claimed tickets |

### Administration
| Command | Permission | Description |
|---|---|---|
| `/override @member` | Admin | Override ticket ownership |
| `/forceclose [reason]` | Admin | Force-close a ticket |
| `/setpriority <level>` | Moderator+ | Change ticket priority |
| `/tickets [status]` | Moderator+ | List all open tickets |

### Rules
| Command | Permission | Description |
|---|---|---|
| `/srules` | Moderator+ | Post staff rules embed |

---

## 🎫 Ticket Lifecycle

```
Customer selects category → Modal with custom questions
           ↓
Ticket channel created with info embed + controls
           ↓
[🎯 Claim] ── Staff claims → stats updated → countdown reset
           ↓
[⚙️ Actions] ── Rename, Add/Remove User, Priority, Transfer, 
                Transcript, Delete, View/Manage Notes
           ↓
[✅ Close] ── Transcript generated → DM to creator → 
              Satisfaction survey → Stats updated → Channel deleted
           ↓
Customer rates 1–5 ⭐ + optional feedback → stored + staff stats updated
```

---

## 🔼 Priority & Escalation

| Priority | SLA Target | Escalation Targets |
|---|---|---|
| ⚪ Low | 24 hours | Administrator, Owner |
| 🔵 Normal | 12 hours | Administrator, Owner |
| 🟡 High | 4 hours | Administrator, Owner |
| 🟠 Urgent | 1 hour | Senior Admin, Administrator, Owner |
| 🔴 Critical | 20 minutes | Senior Admin, Administrator, Owner |

When a claimed ticket receives no staff message within the SLA target, the escalation service automatically:
1. Posts an `@mention` alert to the relevant roles in the ticket channel
2. Sets the ticket status to `escalated`
3. Records the event in the audit log channel

---

## ⏰ Unclaimed Auto-Close

Tickets that remain **unclaimed** for `UNCLAIMED_TICKET_HOURS` (default: 12) hours are automatically:

1. Notified in the ticket channel with a professional closure embed
2. DM'd to the creator with an apology and next steps
3. Transcript generated and stored
4. Ticket closed in the database
5. Audit log entry created
6. Channel deleted after a 30-second delay

---

## 📄 HTML Transcripts

Every closed ticket generates a full HTML transcript including:
- All messages with timestamps and avatars
- Embedded images and attachments
- Embed rendering
- Ticket metadata (category, priority, status, participants)
- Professional dark-theme styling matching Discord's UI

Transcripts are saved to `transcripts/output/` locally by default.

---

## 🌐 FastAPI Dashboard API

The API starts on port 8000 and provides:

| Endpoint | Method | Description |
|---|---|---|
| `/health` | GET | Health check |
| `/tickets/{guild_id}` | GET | List tickets (paginated, filterable) |
| `/tickets/{guild_id}/{ticket_id}` | GET | Get specific ticket |
| `/staff/{guild_id}/leaderboard` | GET | Staff leaderboard |
| `/staff/{guild_id}/{user_id}` | GET | Staff stats |
| `/guilds/{guild_id}` | GET | Guild configuration |
| `/guilds/{guild_id}/audit` | GET | Recent audit logs |
| `/docs` | GET | Interactive Swagger UI |
| `/redoc` | GET | ReDoc documentation |

---

## 🔒 Security Considerations

- All slash commands validate permissions before execution
- Ticket creation validates guild configuration
- Staff-only information (claim countdown, internal notes) is sent ephemerally
- Input sanitisation on all channel names and user input
- Non-root Docker user for container security
- Environment-based secrets (never hardcoded)
- Structured logging with no sensitive data in logs

---

## 📝 Customisation

### Staff Rules
Staff rules are stored in the guild configuration and can be updated via the database directly or through the planned dashboard API. The default set is applied automatically during setup.

### Adding Ticket Categories
1. Add a new key to `TicketCategory.META` in `bot/config.py`
2. Create a new modal class in `bot/modals/ticket_modals.py` extending `BaseTicketModal`
3. Register it in `CATEGORY_MODALS` at the bottom of `ticket_modals.py`

### Custom Escalation Targets
Adjust `ESCALATION_*_MINUTES` in `.env` or `bot/config.py`.

---

## 🐛 Troubleshooting

| Issue | Solution |
|---|---|
| Slash commands not appearing | Wait up to 1 hour for Discord to sync globally, or set `debug_guilds` in `bot/main.py` |
| MongoDB connection failed | Check `MONGODB_URI` and ensure MongoDB is running |
| Bot missing permissions | Re-invite with `Administrator` scope or grant specific permissions |
| Transcripts not saving | Check `TRANSCRIPT_DIR` path exists and is writable |
| Satisfaction survey not sending | User may have DMs disabled — this is handled gracefully |

---

## 📦 Contributing

1. Fork the repository
2. Create a feature branch
3. Follow the existing module structure
4. Add docstrings to all classes and functions
5. Test thoroughly in a development server
6. Submit a pull request

---

## 📄 License

MIT License — see `LICENSE` for details.

---

*Built with ❤️ for professional VPS hosting support teams.*
