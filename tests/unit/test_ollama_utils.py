"""Unit tests for ollama_utils — tasks 3.5."""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest

from src.ollama_utils import ModelInfo, ollama_health_check, ollama_list_models


@pytest.mark.asyncio
async def test_health_check_returns_true_on_200() -> None:
    mock_resp = AsyncMock()
    mock_resp.status_code = 200

    mock_client = AsyncMock()
    mock_client.get = AsyncMock(return_value=mock_resp)
    mock_client.__aenter__ = AsyncMock(return_value=mock_client)
    mock_client.__aexit__ = AsyncMock(return_value=False)

    with patch("src.ollama_utils.httpx.AsyncClient", return_value=mock_client):
        result = await ollama_health_check("http://localhost:11434")
    assert result is True


@pytest.mark.asyncio
async def test_health_check_returns_false_on_connection_error() -> None:
    import httpx

    mock_client = AsyncMock()
    mock_client.get = AsyncMock(side_effect=httpx.ConnectError("refused"))
    mock_client.__aenter__ = AsyncMock(return_value=mock_client)
    mock_client.__aexit__ = AsyncMock(return_value=False)

    with patch("src.ollama_utils.httpx.AsyncClient", return_value=mock_client):
        result = await ollama_health_check("http://localhost:11434")
    assert result is False


@pytest.mark.asyncio
async def test_list_models_parses_two_entries() -> None:
    from unittest.mock import MagicMock

    payload = {
        "models": [
            {"name": "qwen3:27b", "size": 15_000_000_000, "modified_at": "2025-01-01T00:00:00Z"},
            {"name": "llama3.2:3b", "size": 2_000_000_000, "modified_at": "2025-02-01T00:00:00Z"},
        ]
    }
    mock_resp = MagicMock()
    mock_resp.raise_for_status = MagicMock()
    mock_resp.json = MagicMock(return_value=payload)

    mock_client = AsyncMock()
    mock_client.get = AsyncMock(return_value=mock_resp)
    mock_client.__aenter__ = AsyncMock(return_value=mock_client)
    mock_client.__aexit__ = AsyncMock(return_value=False)

    with patch("src.ollama_utils.httpx.AsyncClient", return_value=mock_client):
        models = await ollama_list_models("http://localhost:11434")

    assert len(models) == 2
    assert models[0].name == "qwen3:27b"
    assert models[1].size_bytes == 2_000_000_000


def test_model_info_validates() -> None:
    m = ModelInfo(name="test:7b", size_bytes=1000)
    assert m.name == "test:7b"
    assert m.modified_at is None


def test_ollama_list_models_sync() -> None:
    from unittest.mock import MagicMock
    from src.ollama_utils import ollama_list_models_sync

    payload = {
        "models": [
            {"name": "qwen3:27b", "size": 15_000_000_000},
        ]
    }
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json = MagicMock(return_value=payload)

    mock_client = MagicMock()
    mock_client.get = MagicMock(return_value=mock_resp)
    mock_client.__enter__ = MagicMock(return_value=mock_client)
    mock_client.__exit__ = MagicMock(return_value=False)

    with patch("src.ollama_utils.httpx.Client", return_value=mock_client):
        models = ollama_list_models_sync("http://localhost:11434")

    assert len(models) == 1
    assert models[0].name == "qwen3:27b"


def test_get_default_ollama_model_sync_prefers_thinking() -> None:
    from unittest.mock import MagicMock
    from src.ollama_utils import get_default_ollama_model_sync, ModelInfo

    models = [
        ModelInfo(name="qwen3:27b", size_bytes=1000),
        ModelInfo(name="deepseek-r1:latest", size_bytes=2000),
    ]

    def mock_show(url, json, timeout):
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        if json.get("name") == "deepseek-r1:latest":
            mock_resp.json = MagicMock(return_value={"capabilities": ["reasoning"]})
        else:
            mock_resp.json = MagicMock(return_value={"capabilities": []})
        return mock_resp

    mock_client = MagicMock()
    mock_client.post = MagicMock(side_effect=mock_show)
    mock_client.__enter__ = MagicMock(return_value=mock_client)
    mock_client.__exit__ = MagicMock(return_value=False)

    with (
        patch("src.ollama_utils.ollama_list_models_sync", return_value=models),
        patch("src.ollama_utils.httpx.Client", return_value=mock_client)
    ):
        default_model = get_default_ollama_model_sync("http://localhost:11434")

    assert default_model == "deepseek-r1:latest"


def test_get_default_ollama_model_sync_falls_back_to_first() -> None:
    from src.ollama_utils import get_default_ollama_model_sync, ModelInfo

    models = [
        ModelInfo(name="qwen3:27b", size_bytes=1000),
    ]

    with (
        patch("src.ollama_utils.ollama_list_models_sync", return_value=models),
        patch("src.ollama_utils.ollama_check_reasoning_support", return_value=False)
    ):
        default_model = get_default_ollama_model_sync("http://localhost:11434")

    assert default_model == "qwen3:27b"


def test_resolve_model_name_falls_back_when_not_installed() -> None:
    from src.ollama_utils import resolve_model_name, ModelInfo
    from src.config import SwarmConfig

    config = SwarmConfig()
    config.model.name = "uninstalled-model:latest"

    models = [
        ModelInfo(name="installed-thinking:latest", size_bytes=1000),
    ]

    with (
        patch("src.ollama_utils.ollama_list_models_sync", return_value=models),
        patch("src.ollama_utils.get_default_ollama_model_sync", return_value="installed-thinking:latest")
    ):
        resolved = resolve_model_name(config)

    assert resolved == "installed-thinking:latest"


def test_resolve_model_name_keeps_installed_model() -> None:
    from src.ollama_utils import resolve_model_name, ModelInfo
    from src.config import SwarmConfig

    config = SwarmConfig()
    config.model.name = "installed-model:latest"

    models = [
        ModelInfo(name="installed-model:latest", size_bytes=1000),
    ]

    with patch("src.ollama_utils.ollama_list_models_sync", return_value=models):
        resolved = resolve_model_name(config)

    assert resolved == "installed-model:latest"

