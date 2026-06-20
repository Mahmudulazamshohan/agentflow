"""Structured event payloads for pipeline and agent lifecycle events."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any


def _now() -> str:
    return datetime.now(UTC).isoformat()


@dataclass(frozen=True, slots=True)
class PipelineStartEvent:
    run_id: str
    topic: str
    model_name: str
    pipeline_stages: list[str]
    timestamp: str = field(default_factory=_now)


@dataclass(frozen=True, slots=True)
class PipelineCompleteEvent:
    run_id: str
    output_path: str
    total_duration_ms: float
    timestamp: str = field(default_factory=_now)


@dataclass(frozen=True, slots=True)
class AgentStartEvent:
    run_id: str
    agent_name: str
    model_name: str
    prompt_text: str
    tools: list[str] = field(default_factory=list)
    timestamp: str = field(default_factory=_now)
    thinking_enabled: bool = False


@dataclass(frozen=True, slots=True)
class AgentCompleteEvent:
    run_id: str
    agent_name: str
    output_summary: str
    duration_ms: float
    extra: dict[str, Any] = field(default_factory=dict)
    timestamp: str = field(default_factory=_now)


@dataclass(frozen=True, slots=True)
class AgentErrorEvent:
    run_id: str
    agent_name: str
    error_message: str
    error_type: str
    timestamp: str = field(default_factory=_now)


@dataclass(frozen=True, slots=True)
class AgentThinkingEvent:
    run_id: str
    agent_name: str
    content: str
    timestamp: str = field(default_factory=_now)
