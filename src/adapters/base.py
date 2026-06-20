"""ModelAdapter Protocol — all adapters must satisfy this interface."""

from __future__ import annotations

from collections.abc import AsyncIterator
from typing import Protocol, runtime_checkable

from src.adapters.types import ModelInfo


@runtime_checkable
class ModelAdapter(Protocol):
    """Strategy interface for LLM backends (Ollama, OpenAI, Anthropic, …)."""

    async def generate(
        self,
        model: str,
        prompt: str,
        *,
        system: str | None = None,
        options: dict[str, object] | None = None,
    ) -> str:
        """Generate a complete response string."""
        ...

    async def stream(
        self,
        model: str,
        prompt: str,
        *,
        system: str | None = None,
        options: dict[str, object] | None = None,
    ) -> AsyncIterator[str]:
        """Yield token chunks as they arrive."""
        ...

    async def chat(
        self,
        model: str,
        messages: list[dict[str, str]],
        *,
        options: dict[str, object] | None = None,
    ) -> str:
        """Send a chat message list, return complete response."""
        ...

    async def health_check(self) -> bool:
        """Return True if backend is reachable."""
        ...

    async def list_models(self) -> list[ModelInfo]:
        """Return models available on the backend."""
        ...

    async def close(self) -> None:
        """Release any held resources (e.g. HTTP client)."""
        ...
