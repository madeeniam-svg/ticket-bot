---
name: Discord Ticket Bot Architecture
description: Key decisions, integration points, and conventions for the enterprise ticket bot in discord-ticket-bot/
---

## Repository Pattern
All DB access goes through repo classes (TicketRepository, GuildRepository, StaffRepository, AuditRepository). Services never access raw collections directly. Repos live in `bot/database/repositories/`.

## Service Layer
Services sit between commands/views and repos. All take `(db, bot)` except `StaffService` which takes only `(db)`. Core services: TicketService, StaffService, AuditService, TranscriptService, EscalationService, UnclaimedTicketService.

## Persistent Views
`TicketControlView` and `CategorySelectMenu` use `timeout=None`. They must be re-registered on every bot startup via `bot.add_view(...)` in `on_ready`. Without this, buttons stop responding after a restart.

**Why:** Discord's persistent component system requires the bot to re-register view custom_ids on connect.

## Background Tasks
`EscalationService.start()` and `UnclaimedTicketService.start()` are called from `on_ready`. They run as asyncio Task loops (not discord Tasks) checking every 5min / 10min respectively. Both attach to `bot._escalation_svc` / `bot._unclaimed_svc` to prevent duplicates across reconnects.

## MongoDB Ticket ID Counter
`get_next_ticket_id(db, guild_id)` uses `findOneAndUpdate` on the `counters` collection. Key format: `ticket_id_{guild_id}`. This gives per-guild sequential IDs atomically.

## Embed Factory
`bot/utils/embeds.py` is the SINGLE source of all embed construction. No views, commands, or services create embeds inline — they always call a function from this module. Ensures visual consistency.

## Permissions
`bot/utils/permissions.py` has `can_*` / `is_*` helpers keyed to guild config role IDs (stored in `guild_config["roles"]`). Always pass `guild_config` as a plain dict via `guild_repo.get_dict(guild_id)`.

## Config
`get_config()` returns a frozen singleton `BotConfig` dataclass. All env var defaults live there. `API_HOST`, `API_PORT`, `LOG_FILE`, `LOG_LEVEL` are all in `BotConfig`.

## HTML Transcripts
Saved to `cfg.TRANSCRIPT_DIR` (default `transcripts/output/`). The TranscriptService generates self-contained dark-theme HTML with inline CSS — no external dependencies.

## API Entry Point
FastAPI app in `api/main.py`. DB injected via `request.app.state.db` (set in lifespan). Routes: `/tickets`, `/staff`, `/guilds`. API imports from `bot.*` for shared config/DB — both must be in the same Python path.

## Running the Bot
`python main.py` (bot only), `python main.py api` (FastAPI only), `python main.py both` (dev). Production: use `docker/docker-compose.yml` which runs bot + api as separate containers.

## Key File Locations
- Entry point: `discord-ticket-bot/main.py`
- Bot cog loader: `discord-ticket-bot/bot/main.py`
- Config/constants: `discord-ticket-bot/bot/config.py`
- All embeds: `discord-ticket-bot/bot/utils/embeds.py`
- All permissions: `discord-ticket-bot/bot/utils/permissions.py`
