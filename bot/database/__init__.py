"""Database package — connection management and repositories."""
from bot.database.connection import init_mongo, init_redis, close_connections, ensure_indexes, get_next_ticket_id  # noqa: F401
