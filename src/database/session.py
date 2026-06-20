"""Async SQLAlchemy engine & session factory.

Design decisions:
- Pool configuration is tuned per-engine: Postgres gets pool_pre_ping,
  pool_size, max_overflow, pool_recycle, and pool_timeout. SQLite uses
  StaticPool (required for aiosqlite to share state across async tasks).
- SQL echo can be enabled via DATABASE_ECHO=1 environment variable for
  development debugging.
- get_db() is an async generator that yields a session with auto-commit on
  success and rollback on exception.
"""

from __future__ import annotations

import os
from collections.abc import AsyncGenerator
from contextlib import suppress

from sqlalchemy import text
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from src.database.models import Base

DATABASE_URL = os.environ.get("DATABASE_URL", "sqlite+aiosqlite:///agentflow.db")
DATABASE_ECHO = os.environ.get("DATABASE_ECHO", "").strip() in ("1", "true", "yes")

# ---------------------------------------------------------------------------
# Engine configuration — tuned per dialect
# ---------------------------------------------------------------------------
_is_sqlite = DATABASE_URL.startswith("sqlite")

_engine_kwargs: dict[str, object] = {
    "echo": DATABASE_ECHO,
}

if _is_sqlite:
    # aiosqlite requires StaticPool + check_same_thread=False for shared
    # in-memory databases or when the same connection is reused across tasks.
    _engine_kwargs["connect_args"] = {"check_same_thread": False}
else:
    # Postgres / other networked backends — production pool tuning.
    _engine_kwargs.update(
        {
            "pool_pre_ping": True,  # detect stale connections before use
            "pool_size": 5,  # baseline connection count
            "max_overflow": 10,  # burst headroom above pool_size
            "pool_recycle": 1800,  # recycle connections every 30 min
            "pool_timeout": 30,  # seconds to wait for a connection
        }
    )

engine = create_async_engine(DATABASE_URL, **_engine_kwargs)

async_session = async_sessionmaker(
    bind=engine,
    expire_on_commit=False,
    class_=AsyncSession,
)


async def init_db() -> None:
    """Initialize the database schema (create tables if they do not exist)."""
    if not DATABASE_URL.startswith("sqlite"):
        async with engine.begin() as conn:
            await conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        if DATABASE_URL.startswith("sqlite"):
            with suppress(Exception):
                await conn.execute(
                    text("ALTER TABLE runs ADD COLUMN force BOOLEAN NOT NULL DEFAULT 0")
                )
        if not DATABASE_URL.startswith("sqlite"):
            await conn.execute(
                text(
                    "ALTER TABLE runs ADD COLUMN IF NOT EXISTS force BOOLEAN NOT NULL DEFAULT false"
                )
            )
            await conn.execute(text("ALTER TABLE runs DROP CONSTRAINT IF EXISTS valid_status"))
            await conn.execute(
                text("ALTER TABLE runs DROP CONSTRAINT IF EXISTS ck_runs_valid_status")
            )
            await conn.execute(
                text(
                    "ALTER TABLE runs ADD CONSTRAINT ck_runs_valid_status "
                    "CHECK (status IN ('queued', 'running', 'completed', 'failed', 'cancelled'))"
                )
            )


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """Yield a database session with auto-commit / rollback semantics.

    Usage::

        async for session in get_db():
            result = await session.execute(...)
    """
    async with async_session() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
