"""Swarm runtime context — dependency injection for tools and agents.

Follows LangChain ToolRuntime pattern adapted for agentflow architecture.
Uses contextvars for thread-safe, async-safe context propagation without
modifying tool signatures.

Usage in tools:
    from src.context import get_current_context
    ctx = get_current_context()
    ctx.run_id, ctx.agent_name, ctx.store
"""

from __future__ import annotations

import contextvars
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from langgraph.store.base import BaseStore


@dataclass(frozen=True)
class SwarmContext:
    """Runtime context available to all tools during agent execution.

    Mirrors LangChain's ToolRuntime pattern:
      - runtime.context  → SwarmContext fields (run_id, topic, etc.)
      - runtime.store    → SwarmContext.store (memory store)
    """

    run_id: str = ""
    topic: str = ""
    agent_name: str = ""
    user_id: str = ""
    store: BaseStore | None = None
    metadata: dict[str, Any] = field(default_factory=dict)


_CONTEXT_VAR: contextvars.ContextVar[SwarmContext | None] = contextvars.ContextVar(
    "swarm_context", default=None
)


def get_current_context() -> SwarmContext:
    """Get the active swarm context. Returns empty context if none set."""
    return _CONTEXT_VAR.get() or SwarmContext()


def set_current_context(ctx: SwarmContext) -> contextvars.Token[SwarmContext | None]:
    """Set the active swarm context. Returns token for resetting."""
    return _CONTEXT_VAR.set(ctx)


def reset_context(token: contextvars.Token[SwarmContext | None]) -> None:
    """Reset context to previous value using token from set_current_context."""
    _CONTEXT_VAR.reset(token)
