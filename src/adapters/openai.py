"""OpenAI adapter — stub for future implementation."""

from __future__ import annotations

from collections.abc import AsyncIterator

from src.adapters.types import ModelInfo
from src.config import OpenAIAdapterSettings


class OpenAIAdapter:
    """OpenAI-compatible adapter. Not yet implemented."""

    def __init__(self, settings: OpenAIAdapterSettings) -> None:
        self._settings = settings

    async def generate(self, model: str, prompt: str, **_: object) -> str:
        raise NotImplementedError("OpenAI adapter not yet implemented")  # TODO

    async def stream(self, model: str, prompt: str, **_: object) -> AsyncIterator[str]:
        raise NotImplementedError("OpenAI adapter not yet implemented")  # TODO
        yield  # make mypy happy

    async def chat(self, model: str, messages: list[dict[str, str]], **_: object) -> str:
        raise NotImplementedError("OpenAI adapter not yet implemented")  # TODO

    async def health_check(self) -> bool:
        raise NotImplementedError("OpenAI adapter not yet implemented")  # TODO

    async def list_models(self) -> list[ModelInfo]:
        raise NotImplementedError("OpenAI adapter not yet implemented")  # TODO

    async def close(self) -> None:
        pass
