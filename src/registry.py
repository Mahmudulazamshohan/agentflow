"""Agent registry — register agents by name, discover via entry points."""

from __future__ import annotations

import importlib.metadata
from collections.abc import Callable
from typing import TYPE_CHECKING

from loguru import logger

if TYPE_CHECKING:
    from src.agents.base import Agent

AGENT_REGISTRY: dict[str, type[Agent]] = {}


class UnknownAgentError(KeyError):
    def __init__(self, name: str) -> None:
        registered = list(AGENT_REGISTRY.keys())
        super().__init__(f"Unknown agent '{name}'. Registered: {registered}")
        self.name = name


def register_agent(name: str) -> Callable[[type[Agent]], type[Agent]]:
    """Decorator: @register_agent('researcher') registers a class into AGENT_REGISTRY."""

    def decorator(cls: type[Agent]) -> type[Agent]:
        AGENT_REGISTRY[name] = cls
        logger.debug("Registered agent: '{}'", name)
        return cls

    return decorator


def discover_plugins() -> None:
    """Load third-party agents from 'agentflow.agents' entry point group."""
    try:
        eps = importlib.metadata.entry_points(group="agentflow.agents")
    except Exception as exc:
        logger.debug("Entry point discovery failed: {}", exc)
        return
    for ep in eps:
        try:
            ep.load()
            logger.info("Loaded plugin agent: '{}'", ep.name)
        except Exception as exc:
            logger.warning("Failed to load plugin agent '{}': {}", ep.name, exc)


class AgentFactory:
    @staticmethod
    def build(name: str, **kwargs: object) -> Agent:
        if name not in AGENT_REGISTRY:
            raise UnknownAgentError(name)
        cls = AGENT_REGISTRY[name]
        return cls(**kwargs)  # type: ignore[arg-type]
