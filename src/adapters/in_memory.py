"""InMemoryAdapter — test double returning canned responses."""

from __future__ import annotations

from collections.abc import AsyncIterator

from src.adapters.types import ModelInfo


class InMemoryAdapter:
    """Protocol-compatible test double. Responses keyed by (model, prompt_prefix)."""

    def __init__(self, responses: dict[str, str] | None = None) -> None:
        self._responses = responses or {}
        self.calls: list[dict[str, object]] = []

    def register(self, key: str, response: str) -> None:
        self._responses[key] = response

    def _lookup(self, prompt: str) -> str:
        for key, val in self._responses.items():
            if key in prompt:
                return val
        return f"[InMemoryAdapter: no response registered for prompt starting '{prompt[:40]}']"

    async def generate(
        self,
        model: str,
        prompt: str,
        *,
        system: str | None = None,
        options: dict[str, object] | None = None,
    ) -> str:
        self.calls.append({"method": "generate", "model": model, "prompt": prompt})
        return self._lookup(prompt)

    async def stream(
        self,
        model: str,
        prompt: str,
        *,
        system: str | None = None,
        options: dict[str, object] | None = None,
    ) -> AsyncIterator[str]:
        result = await self.generate(model, prompt, system=system, options=options)

        async def _gen() -> AsyncIterator[str]:
            yield result

        return _gen()

    async def chat(
        self,
        model: str,
        messages: list[dict[str, str]],
        *,
        options: dict[str, object] | None = None,
    ) -> str:
        combined = " ".join(m.get("content", "") for m in messages)
        self.calls.append({"method": "chat", "model": model})
        return self._lookup(combined)

    async def health_check(self) -> bool:
        return True

    async def list_models(self) -> list[ModelInfo]:
        return [ModelInfo(name="in-memory-model")]

    async def close(self) -> None:
        pass
