"""AdapterFactory — resolves config.adapter.kind to a concrete ModelAdapter."""

from __future__ import annotations

from src.adapters.types import UnknownAdapterError
from src.config import SwarmConfig

_REGISTERED_KINDS = ["ollama", "openai", "anthropic", "in_memory"]


def from_config(config: SwarmConfig) -> object:
    """Return a concrete adapter instance for config.adapter.kind."""
    kind = config.adapter.kind

    if kind == "ollama":
        import httpx

        from src.adapters.ollama import OllamaAdapter

        settings = config.adapter.ollama_settings()
        client = httpx.AsyncClient(
            base_url=settings.base_url,
            timeout=httpx.Timeout(settings.request_timeout),
        )
        return OllamaAdapter(settings=settings, client=client)

    if kind == "openai":
        from src.adapters.openai import OpenAIAdapter

        return OpenAIAdapter(settings=config.adapter.openai_settings())

    if kind == "anthropic":
        from src.adapters.anthropic import AnthropicAdapter

        return AnthropicAdapter(settings=config.adapter.anthropic_settings())

    if kind == "in_memory":
        from src.adapters.in_memory import InMemoryAdapter

        return InMemoryAdapter()

    raise UnknownAdapterError(kind, _REGISTERED_KINDS)
