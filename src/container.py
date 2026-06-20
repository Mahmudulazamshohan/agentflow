"""Container — single composition root. Wires all collaborators from config."""

from __future__ import annotations

from src.config import SwarmConfig, load_config
from src.orchestrator import Orchestrator
from src.registry import discover_plugins
from src.skills import SkillLoader, discover_skills


def build(
    config: SwarmConfig | None = None,
    config_path: str | None = None,
    checkpointer: object | None = None,
) -> Orchestrator:
    """Build a fully-wired Orchestrator. Single call site for DI."""
    if config is None:
        config = load_config(config_path)

    discover_plugins()
    discover_skills()

    if checkpointer is None:
        from src.database.checkpointer import get_active_checkpointer
        checkpointer = get_active_checkpointer()

    skill_loader = SkillLoader(config.skills_dir)
    return Orchestrator(config=config, skill_loader=skill_loader, checkpointer=checkpointer)
