"""LangGraph checkpointer manager — configures SQLite or Postgres checkpointing."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from langgraph.checkpoint.memory import MemorySaver
from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver

from src.database.session import DATABASE_URL


def get_postgres_conninfo() -> str | None:
    """Extract standard Postgres connection string if configured."""
    url = DATABASE_URL
    if url.startswith("postgresql") or url.startswith("postgres"):
        if "postgresql+asyncpg://" in url:
            return url.replace("postgresql+asyncpg://", "postgresql://")
        return url
    return None


_CHECKPOINTER_INSTANCE: object | None = None


def get_active_checkpointer() -> object | None:
    """Return the currently active checkpointer singleton."""
    return _CHECKPOINTER_INSTANCE


@asynccontextmanager
async def get_checkpointer() -> AsyncIterator[object]:
    """Yield initialized async checkpointer (AsyncPostgresSaver or MemorySaver)."""
    global _CHECKPOINTER_INSTANCE
    conn_string = get_postgres_conninfo()
    if conn_string:
        async with AsyncPostgresSaver.from_conn_string(conn_string) as saver:
            await saver.setup()
            _CHECKPOINTER_INSTANCE = saver
            yield saver
    else:
        mem_saver = MemorySaver()
        _CHECKPOINTER_INSTANCE = mem_saver
        yield mem_saver
