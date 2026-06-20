"""Skill registry — discover, load, and manage project-local skills."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml
from loguru import logger
from pydantic import BaseModel, Field


class Skill(BaseModel):
    """A loaded skill definition."""

    name: str
    description: str
    tags: list[str] = Field(default_factory=list)
    prompt: str
    tools: list[str] = Field(default_factory=list)
    sub_skills: list[str] = Field(default_factory=list)
    path: str = ""


SKILL_REGISTRY: dict[str, Skill] = {}

_DEFAULT_SKILLS_DIR = Path(__file__).resolve().parent.parent.parent / "skills"


def _load_skill_file(skill_dir: Path) -> Skill | None:
    """Load a skill from its directory (expects skill.yaml)."""
    skill_file = skill_dir / "skill.yaml"
    if not skill_file.exists():
        return None
    try:
        raw = yaml.safe_load(skill_file.read_text(encoding="utf-8"))
        if not isinstance(raw, dict):
            return None
        raw["path"] = str(skill_dir)
        return Skill.model_validate(raw)
    except Exception as exc:
        logger.warning("Failed to load skill at {}: {}", skill_dir, exc)
        return None


def discover_skills(skills_dir: Path | str | None = None) -> dict[str, Skill]:
    """Scan skills directory and register all found skills."""
    root = Path(skills_dir) if skills_dir else _DEFAULT_SKILLS_DIR
    if not root.exists():
        logger.debug("Skills directory not found: {}", root)
        return {}

    discovered: dict[str, Skill] = {}
    for entry in sorted(root.iterdir()):
        if not entry.is_dir() or entry.name.startswith((".", "_")):
            continue
        skill = _load_skill_file(entry)
        if skill:
            discovered[skill.name] = skill
            SKILL_REGISTRY[skill.name] = skill
            logger.debug("Discovered skill: '{}' — {}", skill.name, skill.description)

    logger.info("Discovered {} skills: {}", len(discovered), list(discovered.keys()))
    return discovered


def get_skill(name: str) -> Skill | None:
    """Get a registered skill by name."""
    return SKILL_REGISTRY.get(name)


def list_skills() -> list[dict[str, Any]]:
    """List all registered skills with metadata (for agent discovery)."""
    return [
        {
            "name": s.name,
            "description": s.description,
            "tags": s.tags,
            "tools": s.tools,
        }
        for s in SKILL_REGISTRY.values()
    ]


def get_skill_prompt(name: str) -> str | None:
    """Get just the prompt text for a skill."""
    skill = SKILL_REGISTRY.get(name)
    return skill.prompt if skill else None
