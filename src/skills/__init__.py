"""Skills package — LangChain-style skill loading for agent augmentation.

Includes both:
- SkillLoader: Legacy Claude Code skill loading (from ~/.claude/skills/)
- Skill registry: Project-local skills loaded on-demand by agents
"""

from src.skills.loader import SkillLoader
from src.skills.registry import (
    SKILL_REGISTRY,
    Skill,
    discover_skills,
    get_skill,
    get_skill_prompt,
    list_skills,
)

__all__ = [
    "SKILL_REGISTRY",
    "Skill",
    "SkillLoader",
    "discover_skills",
    "get_skill",
    "get_skill_prompt",
    "list_skills",
]
