"""Swarm configuration — Pydantic v2 models with YAML + env-var loading."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import BaseModel, Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class OllamaConfig(BaseModel):
    base_url: str = "http://localhost:11434"
    request_timeout: float = 3600.0
    max_retries: int = 3
    keep_alive: int | str | None = None
    num_thread: int | None = None
    num_gpu: int | None = None


class OpenAIConfig(BaseModel):
    api_key: str = ""
    base_url: str = "https://api.openai.com/v1"
    request_timeout: float = 120.0


class ModelConfig(BaseModel):
    name: str = "qwen3:27b"
    temperature: float = 0.3
    num_predict: int = 8192
    num_ctx: int = 131072
    max_retries: int = 0


class RuntimeConfig(BaseModel):
    max_concurrent_calls: int = 1
    max_concurrent_runs: int = Field(default=1, ge=1)


class OutputConfig(BaseModel):
    dir: str = "./kb"
    force: bool = False
    template: str = "knowledge_base.md.j2"


class MCPServerConfig(BaseModel):
    transport: Literal["stdio", "http", "sse"] = "stdio"
    command: str = ""
    args: list[str] = Field(default_factory=list)
    env: dict[str, str] = Field(default_factory=dict)
    url: str = ""
    headers: dict[str, str] = Field(default_factory=dict)


class MemoryConfig(BaseModel):
    enabled: bool = True
    backend: Literal["memory", "postgres"] = "memory"
    embedding_model: str = ""
    embedding_dims: int | None = Field(
        default=None,
        description=(
            "Explicit vector dimensions for the embedding model. "
            "When set, skips the automatic probe and uses this value directly. "
            "Required when the probe cannot reach Ollama at startup (e.g. Docker). "
            "Common values: 768 (nomic-embed-text, embeddinggemma), 1024 (mxbai-embed-large), "
            "1536 (text-embedding-3-small / ada-002)."
        ),
    )


class AgentConfig(BaseModel):
    enabled: bool = True
    temperature: float | None = None
    num_predict: int | None = None
    reasoning: bool | None = None  # None = use global default; False = disable for this agent
    system_prompt_append: str = ""
    skills: list[str] = Field(default_factory=list)
    tools: list[str] = Field(default_factory=list)
    max_tool_iterations: int = Field(default=10, ge=1, le=50)


class AgentsConfig(BaseModel):
    researcher: AgentConfig = Field(default_factory=AgentConfig)
    critic: AgentConfig = Field(default_factory=AgentConfig)
    writer: AgentConfig = Field(default_factory=AgentConfig)
    extra: dict[str, AgentConfig] = Field(default_factory=dict)

    @model_validator(mode="after")
    def writer_must_be_enabled(self) -> AgentsConfig:
        if not self.writer.enabled:
            raise ValueError("agents.writer.enabled cannot be false — Writer is required")
        return self

    def get(self, name: str) -> AgentConfig:
        if hasattr(self, name) and name != "extra":
            return getattr(self, name)  # type: ignore[no-any-return]
        return self.extra.get(name, AgentConfig())


class CriticConfig(BaseModel):
    threshold: float = Field(default=0.70, ge=0.0, le=1.0)
    max_retries: int = 2
    on_quality_fail: Literal["regenerate_previous", "skip", "abort"] = "regenerate_previous"


class SwarmConfig(BaseModel):
    model_config = SettingsConfigDict(extra="forbid")

    provider: Literal["ollama", "openai"] = "ollama"
    ollama: OllamaConfig = Field(default_factory=OllamaConfig)
    openai: OpenAIConfig = Field(default_factory=OpenAIConfig)
    model: ModelConfig = Field(default_factory=ModelConfig)
    runtime: RuntimeConfig = Field(default_factory=RuntimeConfig)
    output: OutputConfig = Field(default_factory=OutputConfig)
    critic: CriticConfig = Field(default_factory=CriticConfig)
    memory: MemoryConfig = Field(default_factory=MemoryConfig)
    agents: AgentsConfig = Field(default_factory=AgentsConfig)
    mcp_servers: dict[str, MCPServerConfig] = Field(default_factory=dict)
    skills_dir: str = str(Path.home() / ".claude" / "skills")

    @model_validator(mode="before")
    @classmethod
    def _migrate_adapter_key(cls, data: Any) -> Any:  # noqa: ANN401
        """Accept legacy 'adapter.kind' → map to 'provider' for backward compat."""
        if not isinstance(data, dict):
            return data
        if "adapter" in data and "provider" not in data:
            adapter = data.pop("adapter", {})
            kind = adapter.get("kind", "ollama")
            if kind in ("ollama", "openai"):
                data["provider"] = kind
            settings = adapter.get("settings", {})
            if settings and kind == "ollama" and "ollama" not in data:
                data["ollama"] = settings
            elif settings and kind == "openai" and "openai" not in data:
                data["openai"] = settings
        return data


# ── YAML + env loading ────────────────────────────────────────────────────────

_SEARCH_PATHS: list[Path] = [
    Path("agentflow.yaml"),
    Path.home() / ".config" / "agentflow" / "config.yaml",
]


class _EnvSettings(BaseSettings):
    """Flat env-var overlay using AGENTFLOW_ prefix with __ nesting."""

    model_config = SettingsConfigDict(
        env_prefix="AGENTFLOW_",
        env_nested_delimiter="__",
        extra="allow",
    )

    provider: str | None = None
    ollama: dict[str, Any] = Field(default_factory=dict)
    openai: dict[str, Any] = Field(default_factory=dict)
    model: dict[str, Any] = Field(default_factory=dict)
    runtime: dict[str, Any] = Field(default_factory=dict)
    output: dict[str, Any] = Field(default_factory=dict)
    agents: dict[str, Any] = Field(default_factory=dict)
    memory: dict[str, Any] = Field(default_factory=dict)
    skills_dir: str | None = None


def _deep_merge(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    result = dict(base)
    for k, v in override.items():
        if k in result and isinstance(result[k], dict) and isinstance(v, dict):
            result[k] = _deep_merge(result[k], v)
        else:
            result[k] = v
    return result


def load_config(config_path: str | Path | None = None) -> SwarmConfig:
    """Load config from YAML + env-var overrides.

    Search order: --config flag → ./agentflow.yaml → ~/.config/agentflow/config.yaml.
    Env vars (AGENTFLOW_*) take precedence over file values.
    """
    raw: dict[str, Any] = {}

    candidates: list[Path] = []
    if config_path is not None:
        candidates.append(Path(config_path))
    candidates.extend(_SEARCH_PATHS)

    skills_dir_env = os.environ.get("AGENTFLOW_SKILLS_DIR")

    for path in candidates:
        if path.exists():
            with path.open() as fh:
                loaded = yaml.safe_load(fh) or {}
            raw = _deep_merge(raw, loaded)
            break

    env = _EnvSettings()
    for field in ("ollama", "openai", "model", "runtime", "output", "agents", "memory"):
        env_val = getattr(env, field)
        if env_val:
            existing = raw.get(field, {})
            raw[field] = _deep_merge(existing, env_val)
    if env.provider:
        raw["provider"] = env.provider
    if env.skills_dir:
        raw["skills_dir"] = env.skills_dir
    if skills_dir_env:
        raw["skills_dir"] = skills_dir_env

    return SwarmConfig.model_validate(raw)
