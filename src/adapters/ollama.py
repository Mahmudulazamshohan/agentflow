"""Ollama adapter — direct httpx calls to /api/generate and /api/chat."""

from __future__ import annotations

import json
from collections.abc import AsyncIterator

import httpx
from loguru import logger
from tenacity import (
    retry,
    retry_if_exception,
    stop_after_attempt,
    wait_exponential,
)

from src.adapters.types import ModelInfo, ModelNotFoundError, OllamaError
from src.config import OllamaAdapterSettings


def _is_retryable(exc: BaseException) -> bool:
    if isinstance(exc, httpx.ConnectError | httpx.TimeoutException):
        return True
    if isinstance(exc, OllamaError) and not isinstance(exc, ModelNotFoundError):
        return True
    return False


class OllamaAdapter:
    """Concrete ModelAdapter for Ollama backend."""

    def __init__(
        self,
        settings: OllamaAdapterSettings,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        self._settings = settings
        self._client = client or httpx.AsyncClient(
            base_url=settings.base_url,
            timeout=httpx.Timeout(settings.request_timeout),
        )

    # ── helpers ────────────────────────────────────────────────────────────

    def _make_retry(self) -> object:
        return retry(
            retry=retry_if_exception(_is_retryable),
            stop=stop_after_attempt(self._settings.max_attempts),
            wait=wait_exponential(multiplier=1, min=2, max=30),
            reraise=True,
        )

    def _check_model_not_found(self, resp: httpx.Response, model: str) -> None:
        if resp.status_code == 404:
            body = resp.text.lower()
            if "model" in body:
                raise ModelNotFoundError(model)
            raise OllamaError(f"Ollama 404: {resp.text}")
        if resp.status_code >= 500 or resp.status_code == 429:
            raise OllamaError(f"Ollama {resp.status_code}: {resp.text}")
        resp.raise_for_status()

    # ── public API ─────────────────────────────────────────────────────────

    async def generate(
        self,
        model: str,
        prompt: str,
        *,
        system: str | None = None,
        options: dict[str, object] | None = None,
    ) -> str:
        chunks: list[str] = []
        async for chunk in await self.stream(model, prompt, system=system, options=options):
            chunks.append(chunk)
        return "".join(chunks)

    async def stream(
        self,
        model: str,
        prompt: str,
        *,
        system: str | None = None,
        options: dict[str, object] | None = None,
    ) -> AsyncIterator[str]:
        payload: dict[str, object] = {"model": model, "prompt": prompt, "stream": True}
        if system:
            payload["system"] = system
        if options:
            payload["options"] = options

        @self._make_retry()  # type: ignore[misc]
        async def _do() -> AsyncIterator[str]:
            async with self._client.stream("POST", "/api/generate", json=payload) as resp:
                self._check_model_not_found(resp, model)
                async for line in resp.aiter_lines():
                    if not line:
                        continue
                    try:
                        data = json.loads(line)
                    except json.JSONDecodeError:
                        continue
                    if token := data.get("response"):
                        yield token
                    if data.get("done"):
                        break

        return _do()

    async def chat(
        self,
        model: str,
        messages: list[dict[str, str]],
        *,
        options: dict[str, object] | None = None,
    ) -> str:
        payload: dict[str, object] = {"model": model, "messages": messages, "stream": False}
        if options:
            payload["options"] = options

        @self._make_retry()  # type: ignore[misc]
        async def _do() -> str:
            resp = await self._client.post("/api/chat", json=payload)
            self._check_model_not_found(resp, model)
            data = resp.json()
            return str(data["message"]["content"])

        return await _do()

    async def health_check(self) -> bool:
        try:
            resp = await self._client.get("/api/tags", timeout=5.0)
            return resp.status_code == 200
        except Exception as exc:
            logger.debug("Ollama health check failed: {}", exc)
            return False

    async def list_models(self) -> list[ModelInfo]:
        resp = await self._client.get("/api/tags")
        resp.raise_for_status()
        data = resp.json()
        results: list[ModelInfo] = []
        for m in data.get("models", []):
            results.append(
                ModelInfo(
                    name=m["name"],
                    size_bytes=m.get("size", 0),
                    modified_at=m.get("modified_at"),
                )
            )
        return results

    async def close(self) -> None:
        await self._client.aclose()
