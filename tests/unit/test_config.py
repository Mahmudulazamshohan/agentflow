"""Tests for SwarmConfig loading — tasks 2.6."""

from __future__ import annotations

import os
import textwrap
from pathlib import Path

import pytest
from pydantic import ValidationError

from src.config import SwarmConfig, load_config


def test_defaults() -> None:
    cfg = SwarmConfig()
    assert cfg.model.name == "qwen3:27b"
    assert cfg.provider == "ollama"
    assert cfg.ollama.base_url == "http://localhost:11434"
    assert cfg.ollama.keep_alive is None
    assert cfg.runtime.max_concurrent_calls == 1
    assert cfg.agents.writer.enabled is True


def test_writer_disabled_rejected() -> None:
    with pytest.raises(ValidationError, match="Writer is required"):
        SwarmConfig.model_validate({"agents": {"writer": {"enabled": False}}})


def test_unknown_provider_rejected() -> None:
    with pytest.raises(ValidationError):
        SwarmConfig.model_validate({"provider": "anthropic"})


def test_yaml_file_load(tmp_path: Path) -> None:
    cfg_file = tmp_path / "agentflow.yaml"
    cfg_file.write_text(
        textwrap.dedent("""\
        model:
          name: llama3.2:3b
    """)
    )
    cfg = load_config(cfg_file)
    assert cfg.model.name == "llama3.2:3b"


def test_env_override(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    cfg_file = tmp_path / "agentflow.yaml"
    cfg_file.write_text("model:\n  name: qwen3:27b\n")
    monkeypatch.setenv("AGENTFLOW_MODEL__NAME", "llama3.2:3b")
    cfg = load_config(cfg_file)
    assert cfg.model.name == "llama3.2:3b"


def test_ollama_runtime_options() -> None:
    cfg = SwarmConfig.model_validate(
        {"ollama": {"keep_alive": "30m", "num_thread": 10, "num_gpu": 999}}
    )
    assert cfg.ollama.keep_alive == "30m"
    assert cfg.ollama.num_thread == 10
    assert cfg.ollama.num_gpu == 999


def test_provider_env_override(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    cfg_file = tmp_path / "agentflow.yaml"
    cfg_file.write_text("provider: ollama\n")
    monkeypatch.setenv("AGENTFLOW_PROVIDER", "openai")
    cfg = load_config(cfg_file)
    assert cfg.provider == "openai"


def test_no_config_files_uses_defaults(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)
    for key in list(os.environ):
        if key.startswith("AGENTFLOW_"):
            monkeypatch.delenv(key)
    cfg = load_config()
    assert cfg.model.name == "qwen3:27b"


def test_extra_agent_config() -> None:
    cfg = SwarmConfig.model_validate({"agents": {"extra": {"translator": {"skills": ["python"]}}}})
    assert cfg.agents.get("translator").skills == ["python"]


def test_legacy_adapter_migration() -> None:
    """Legacy 'adapter.kind' YAML is migrated to 'provider'."""
    cfg = SwarmConfig.model_validate(
        {
            "adapter": {
                "kind": "ollama",
                "settings": {"base_url": "http://custom:11434"},
            }
        }
    )
    assert cfg.provider == "ollama"
    assert cfg.ollama.base_url == "http://custom:11434"
