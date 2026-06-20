"""Thin httpx utilities for Ollama daemon health-check and model listing."""

from __future__ import annotations

import contextlib
from datetime import datetime

from typing import TYPE_CHECKING

import httpx
from loguru import logger
from pydantic import BaseModel

if TYPE_CHECKING:
    from src.config import SwarmConfig


class ModelInfo(BaseModel):
    name: str
    size_bytes: int
    modified_at: datetime | None = None


async def ollama_health_check(base_url: str, timeout: float = 5.0) -> bool:
    """Return True if Ollama daemon is reachable at base_url."""
    try:
        async with httpx.AsyncClient() as client:
            resp = await client.get(f"{base_url}/api/tags", timeout=timeout)
            return resp.status_code == 200
    except Exception as exc:
        logger.debug("Ollama health check failed: {}", exc)
        return False


async def ollama_list_models(base_url: str) -> list[ModelInfo]:
    """Return parsed ModelInfo list from GET /api/tags."""
    async with httpx.AsyncClient() as client:
        resp = await client.get(f"{base_url}/api/tags", timeout=30.0)
        resp.raise_for_status()
    data = resp.json()
    results: list[ModelInfo] = []
    for m in data.get("models", []):
        raw_ts = m.get("modified_at")
        modified: datetime | None = None
        if raw_ts:
            with contextlib.suppress(ValueError):
                modified = datetime.fromisoformat(raw_ts.replace("Z", "+00:00"))
        results.append(ModelInfo(name=m["name"], size_bytes=m.get("size", 0), modified_at=modified))
    return results


def ollama_check_reasoning_support(base_url: str, model_name: str) -> bool:
    """Check if model supports reasoning via POST /api/show (synchronous)."""
    try:
        with httpx.Client() as client:
            resp = client.post(
                f"{base_url}/api/show",
                json={"name": model_name},
                timeout=1.0,
            )
            if resp.status_code == 200:
                data = resp.json()
                capabilities = data.get("capabilities", [])
                return "reasoning" in capabilities
    except Exception as exc:
        logger.debug("Failed to check reasoning support for model '{}': {}", model_name, exc)
    return False


def ollama_list_models_sync(base_url: str) -> list[ModelInfo]:
    """Return parsed ModelInfo list from GET /api/tags (synchronous)."""
    try:
        with httpx.Client() as client:
            resp = client.get(f"{base_url}/api/tags", timeout=5.0)
            if resp.status_code == 200:
                data = resp.json()
                results: list[ModelInfo] = []
                for m in data.get("models", []):
                    raw_ts = m.get("modified_at")
                    modified: datetime | None = None
                    if raw_ts:
                        with contextlib.suppress(ValueError):
                            modified = datetime.fromisoformat(raw_ts.replace("Z", "+00:00"))
                    results.append(ModelInfo(name=m["name"], size_bytes=m.get("size", 0), modified_at=modified))
                return results
    except Exception as exc:
        logger.debug("Ollama list models (sync) failed: {}", exc)
    return []


def get_default_ollama_model_sync(base_url: str) -> str | None:
    """Return default model by checking installed ones: first thinking, then first non-thinking (synchronous)."""
    try:
        models = ollama_list_models_sync(base_url)
        if not models:
            return None

        # Check models for reasoning support
        for m in models:
            if ollama_check_reasoning_support(base_url, m.name):
                return m.name

        # If no reasoning model is found, return the first available model
        return models[0].name
    except Exception as exc:
        logger.debug("Failed to get default Ollama model: {}", exc)
    return None


def resolve_model_name(config: SwarmConfig, requested_model: str | None = None) -> str:
    """Resolve the model name to use, falling back to an installed thinking/non-thinking model if the configured one is not available."""
    model_name = requested_model or config.model.name
    if config.provider == "ollama":
        installed_models = [m.name for m in ollama_list_models_sync(config.ollama.base_url)]
        if installed_models and model_name not in installed_models:
            fallback = get_default_ollama_model_sync(config.ollama.base_url)
            if fallback:
                logger.info(
                    "Model '{}' is not installed. Falling back to default: '{}'",
                    model_name,
                    fallback,
                )
                return fallback
    return model_name


