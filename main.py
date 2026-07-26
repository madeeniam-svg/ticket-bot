"""
Entry point for the Discord Ticket Bot.

Run with:
    python main.py         — starts the Discord bot
    python main.py api     — starts the FastAPI dashboard API
    python main.py both    — starts both (not recommended for production; use Docker instead)
"""

from __future__ import annotations

import sys


def main() -> None:
    mode = sys.argv[1] if len(sys.argv) > 1 else "bot"

    if mode == "bot":
        _run_bot()
    elif mode == "api":
        _run_api()
    elif mode == "both":
        _run_both()
    else:
        print(f"Unknown mode '{mode}'. Use: bot | api | both")
        sys.exit(1)


def _run_bot() -> None:
    from bot.main import run
    run()


def _run_api() -> None:
    import uvicorn
    from bot.config import get_config
    cfg = get_config()
    uvicorn.run(
        "api.main:app",
        host=cfg.API_HOST,
        port=cfg.API_PORT,
        reload=False,
        workers=1,
    )


def _run_both() -> None:
    import asyncio
    import threading
    import uvicorn
    from bot.config import get_config
    from bot.main import run

    cfg = get_config()

    def run_api() -> None:
        uvicorn.run(
            "api.main:app",
            host=cfg.API_HOST,
            port=cfg.API_PORT,
            reload=False,
            log_level="warning",
        )

    api_thread = threading.Thread(target=run_api, daemon=True)
    api_thread.start()
    run()  # Bot blocks the main thread


if __name__ == "__main__":
    main()
