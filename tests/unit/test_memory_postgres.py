from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest
from langgraph.checkpoint.memory import MemorySaver
from langgraph.store.memory import InMemoryStore

from src.config import SwarmConfig
from src.database.checkpointer import get_checkpointer, get_postgres_conninfo
from src.memory.provider import lifespan_memory_store, probe_embedding_dimensions


def test_get_postgres_conninfo() -> None:
    # sqlite url should return None
    with patch("src.database.checkpointer.DATABASE_URL", "sqlite+aiosqlite:///test.db"):
        assert get_postgres_conninfo() is None

    # postgres asyncpg url should convert to standard postgres
    with patch("src.database.checkpointer.DATABASE_URL", "postgresql+asyncpg://user:pass@host/db"):
        assert get_postgres_conninfo() == "postgresql://user:pass@host/db"

    # standard postgres url should remain unchanged
    with patch("src.database.checkpointer.DATABASE_URL", "postgresql://user:pass@host/db"):
        assert get_postgres_conninfo() == "postgresql://user:pass@host/db"


@pytest.mark.asyncio
async def test_probe_embedding_dimensions() -> None:
    config = SwarmConfig()
    config.provider = "openai"
    config.openai.api_key = "test-key"

    # Mock success response from OpenAI embedding endpoint
    mock_response = {
        "data": [
            {
                "embedding": [0.1] * 1536,
            }
        ]
    }

    from unittest.mock import MagicMock
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = mock_response

    with patch("httpx.AsyncClient.post", new_callable=AsyncMock) as mock_post:
        mock_post.return_value = mock_resp
        dims = await probe_embedding_dimensions(config)
        assert dims == 1536

    # Test failure raises RuntimeError (fail-loud, no silent fallback to 1536)
    with patch("httpx.AsyncClient.post", side_effect=Exception("API error")):
        with pytest.raises(RuntimeError, match="Cannot determine embedding dimensions"):
            await probe_embedding_dimensions(config)


@pytest.mark.asyncio
async def test_probe_embedding_dimensions_explicit_override() -> None:
    """When embedding_dims is set in config, the probe should be skipped entirely."""
    config = SwarmConfig()
    config.memory.embedding_dims = 768

    # Even if the API would fail, the explicit override takes precedence
    with patch("httpx.AsyncClient.post", side_effect=Exception("should not be called")):
        dims = await probe_embedding_dimensions(config)
        assert dims == 768


@pytest.mark.asyncio
async def test_lifespan_memory_store_fallback() -> None:
    config = SwarmConfig()
    config.memory.backend = "memory"

    async with lifespan_memory_store(config) as store:
        assert isinstance(store, InMemoryStore)


@pytest.mark.asyncio
async def test_get_checkpointer_fallback() -> None:
    with patch("src.database.checkpointer.DATABASE_URL", "sqlite+aiosqlite:///test.db"):
        async with get_checkpointer() as checkpointer:
            assert isinstance(checkpointer, MemorySaver)
