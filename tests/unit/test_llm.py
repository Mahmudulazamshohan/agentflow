"""Unit tests for get_llm factory — tasks 3.4."""

from __future__ import annotations

import pytest
from langchain_core.language_models.chat_models import BaseChatModel

from src.config import SwarmConfig
from src.llm import get_llm


def test_get_llm_returns_base_chat_model_for_ollama() -> None:
    cfg = SwarmConfig()
    llm = get_llm(cfg)
    assert isinstance(llm, BaseChatModel)


def test_get_llm_ollama_uses_model_name() -> None:
    cfg = SwarmConfig.model_validate({"model": {"name": "llama3.2:3b"}})
    llm = get_llm(cfg)
    # unwrap retry wrapper if present
    base = getattr(llm, "bound", llm)
    if hasattr(base, "model"):
        assert base.model == "llama3.2:3b"


def test_get_llm_openai_provider() -> None:
    cfg = SwarmConfig.model_validate(
        {
            "provider": "openai",
            "openai": {"api_key": "sk-test"},
            "model": {"name": "gpt-4o-mini"},
        }
    )
    llm = get_llm(cfg)
    assert isinstance(llm, BaseChatModel)


def test_get_llm_raises_on_unknown_provider() -> None:
    with pytest.raises(ValueError, match="Unknown provider"):
        # bypass Pydantic validation via direct object manipulation
        cfg = SwarmConfig()
        object.__setattr__(cfg, "provider", "vllm")  # type: ignore[arg-type]
        get_llm(cfg)


def test_get_llm_applies_agent_temperature_override() -> None:
    cfg = SwarmConfig.model_validate({"model": {"temperature": 0.7}})
    agent_cfg = cfg.agents.get("writer")
    agent_cfg.temperature = 0.1
    llm = get_llm(cfg, agent_overrides=agent_cfg)
    # Extract actual model from possible retry wrapper
    base = getattr(llm, "bound", llm)
    if hasattr(base, "temperature"):
        assert base.temperature == pytest.approx(0.1)


def test_get_llm_ollama_applies_runtime_options() -> None:
    cfg = SwarmConfig.model_validate(
        {
            "ollama": {"keep_alive": "30m", "num_thread": 10, "num_gpu": 999},
            "agents": {"critic": {"reasoning": False}},
        }
    )
    llm = get_llm(cfg, agent_overrides=cfg.agents.critic)
    base = getattr(llm, "bound", llm)
    assert base.keep_alive == "30m"
    assert base.num_thread == 10
    assert base.num_gpu == 999


def test_get_llm_no_retry_when_max_retries_zero() -> None:
    cfg = SwarmConfig.model_validate({"model": {"max_retries": 0}})
    llm = get_llm(cfg)
    from langchain_ollama import ChatOllama

    # Should be plain ChatOllama, not wrapped
    assert isinstance(llm, ChatOllama)


def test_get_llm_wraps_with_retry_when_max_retries_positive() -> None:
    cfg = SwarmConfig.model_validate({"model": {"max_retries": 3}})
    llm = get_llm(cfg)
    # Wrapped model has a 'bound' attribute (RunnableRetry)
    assert hasattr(llm, "bound") or hasattr(llm, "_retrying")


def test_get_llm_fallback_reasoning_when_not_supported() -> None:
    from unittest.mock import patch

    cfg = SwarmConfig.model_validate({"model": {"name": "qwen3-coder:30b"}})

    with patch("src.ollama_utils.ollama_check_reasoning_support", return_value=False) as mock_check:
        llm = get_llm(cfg)
        mock_check.assert_called_once_with(cfg.ollama.base_url, "qwen3-coder:30b")
        base = getattr(llm, "bound", llm)
        assert base.reasoning is False
