"""Memory store provider — configurable backend for agent long-term memory.

Supports InMemoryStore (dev) and AsyncPostgresStore (production with pgvector).
"""

from __future__ import annotations

import contextlib
from collections.abc import AsyncIterator, Sequence
from typing import TYPE_CHECKING

import httpx
from langgraph.store.memory import InMemoryStore
from langgraph.store.postgres import AsyncPostgresStore
from langgraph.store.postgres.base import PostgresIndexConfig
from loguru import logger

from src.database.checkpointer import get_postgres_conninfo

if TYPE_CHECKING:
    from langgraph.store.base import BaseStore

    from src.config import MemoryConfig, SwarmConfig


class MemoryNamespace(tuple[str, ...]):
    """Type-safe namespace for memory operations."""

    @classmethod
    def for_agent(cls, agent_name: str, run_id: str = "") -> MemoryNamespace:
        parts: tuple[str, ...] = ("agents", agent_name)
        if run_id:
            parts = (*parts, run_id)
        return cls(parts)

    @classmethod
    def for_user(cls, user_id: str) -> MemoryNamespace:
        return cls(("users", user_id))

    @classmethod
    def shared(cls) -> MemoryNamespace:
        return cls(("shared",))

    @classmethod
    def for_topic(cls, topic: str) -> MemoryNamespace:
        return cls(("topics", topic))


_STORE_INSTANCE: BaseStore | None = None


async def get_embeddings(texts: list[str], config: SwarmConfig) -> list[list[float]]:
    """Fetch embeddings dynamically from Ollama or OpenAI based on config."""
    if not texts:
        return []

    if config.provider == "openai":
        url = f"{config.openai.base_url}/embeddings"
        headers = {
            "Authorization": f"Bearer {config.openai.api_key}",
            "Content-Type": "application/json",
        }
        model = config.memory.embedding_model or "text-embedding-3-small"
        payload = {"input": texts, "model": model}
        async with httpx.AsyncClient() as client:
            resp = await client.post(url, json=payload, headers=headers, timeout=30.0)
            resp.raise_for_status()
            data = resp.json()
            return [item["embedding"] for item in data["data"]]
    else:
        # Ollama provider
        url = f"{config.ollama.base_url}/api/embed"
        model = config.memory.embedding_model or config.model.name
        payload = {"model": model, "input": texts}
        async with httpx.AsyncClient() as client:
            resp = await client.post(url, json=payload, timeout=30.0)
            resp.raise_for_status()
            data = resp.json()
            # mypy type validation helper
            embeddings: list[list[float]] = []
            for item in data.get("embeddings", []):
                if isinstance(item, list):
                    embeddings.append([float(x) for x in item])
            return embeddings


async def probe_embedding_dimensions(config: SwarmConfig) -> int:
    """Detect vector embedding dimensions for the configured embedding model.

    Resolution order:
      1. ``memory.embedding_dims`` in config (explicit override, safest).
      2. Live probe of the embedding API (Ollama or OpenAI).
      3. Hard failure — the old silent fallback to 1536 caused data corruption
         when the probe model returned a different number of dimensions later.
    """
    # 1. Explicit override: trust the user-configured value.
    if config.memory.embedding_dims is not None:
        logger.info(
            "Using configured embedding dimensions: {} (from memory.embedding_dims)",
            config.memory.embedding_dims,
        )
        return config.memory.embedding_dims

    # 2. Live probe.
    embedding_model = config.memory.embedding_model or config.model.name
    try:
        embeddings = await get_embeddings(["dimension probe"], config)
        if embeddings and len(embeddings[0]) > 0:
            dims = len(embeddings[0])
            logger.info(
                "Detected embedding dimensions: {} (model: {})", dims, embedding_model
            )
            return dims
    except Exception as exc:
        logger.error(
            "Failed to probe embedding dimensions from model '{}': {}. "
            "To fix this, set 'memory.embedding_dims' in agentflow.yaml or via "
            "AGENTFLOW_MEMORY__EMBEDDING_DIMS env var. "
            "For embeddinggemma/nomic-embed-text use 768, "
            "for mxbai-embed-large use 1024, "
            "for OpenAI text-embedding-3-small/ada-002 use 1536.",
            embedding_model,
            exc,
        )
        raise RuntimeError(
            f"Cannot determine embedding dimensions for model '{embedding_model}': {exc}. "
            "Set 'memory.embedding_dims' explicitly to avoid a schema mismatch."
        ) from exc

    # The probe returned an empty result — treat this the same as a failure.
    raise RuntimeError(
        f"Embedding probe returned no vectors for model '{embedding_model}'. "
        "Set 'memory.embedding_dims' explicitly."
    )


@contextlib.asynccontextmanager
async def lifespan_memory_store(config: SwarmConfig) -> AsyncIterator[BaseStore]:
    """Manage lifecycle of the memory store (establishing pool and running setup)."""
    global _STORE_INSTANCE

    if config.memory.enabled and config.memory.backend == "postgres":
        conn_string = get_postgres_conninfo()
        if not conn_string:
            raise ValueError(
                "Postgres backend requested for memory, but DATABASE_URL "
                "is not a Postgres connection string."
            )

        dims = await probe_embedding_dimensions(config)

        async def _embed(texts: Sequence[str]) -> list[list[float]]:
            return await get_embeddings(list(texts), config)

        index_config: PostgresIndexConfig = {"dims": dims, "embed": _embed, "fields": ["content"]}

        async with AsyncPostgresStore.from_conn_string(
            conn_string,
            index=index_config,
        ) as store:
            await store.setup()
            _STORE_INSTANCE = store
            yield store
    else:
        # Fallback/InMemoryStore
        mem_store = InMemoryStore()
        _STORE_INSTANCE = mem_store
        yield mem_store


def get_memory_store(config: MemoryConfig | None = None) -> BaseStore:
    """Return the singleton memory store instance."""
    global _STORE_INSTANCE
    if _STORE_INSTANCE is not None:
        return _STORE_INSTANCE

    # Sync context / test fallback
    _STORE_INSTANCE = InMemoryStore()
    return _STORE_INSTANCE


def reset_memory_store() -> None:
    """Reset the memory store singleton."""
    global _STORE_INSTANCE
    _STORE_INSTANCE = None
