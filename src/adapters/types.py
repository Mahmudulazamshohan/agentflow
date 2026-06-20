"""Shared types for adapters."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel


class ModelInfo(BaseModel):
    name: str
    size_bytes: int = 0
    modified_at: datetime | None = None


class OllamaError(Exception):
    """Base Ollama error."""


class ModelNotFoundError(OllamaError):
    """Raised when the requested model is not pulled."""

    def __init__(self, model: str) -> None:
        super().__init__(f"Model '{model}' not found on Ollama daemon. Run: ollama pull {model}")
        self.model = model


class AdapterError(Exception):
    """Generic adapter error."""


class UnknownAdapterError(AdapterError):
    """Unknown adapter kind."""

    def __init__(self, kind: str, registered: list[str]) -> None:
        super().__init__(f"Unknown adapter kind '{kind}'. Registered: {registered}")
