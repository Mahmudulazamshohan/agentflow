"""SkillLoader — reads Claude Code skill markdown files and injects into agent prompts."""

from __future__ import annotations

from pathlib import Path

from loguru import logger


class SkillLoader:
    """Loads skill bodies from ~/.claude/skills/<slug>/SKILL.md."""

    def __init__(self, skills_dir: str | Path | None = None) -> None:
        if skills_dir is not None:
            self._root = Path(skills_dir)
        else:
            self._root = Path.home() / ".claude" / "skills"

    def load(self, slugs: list[str]) -> dict[str, str]:
        """Return slug→body for each slug. Log WARNING and skip missing."""
        result: dict[str, str] = {}
        for slug in slugs:
            path = self._root / slug / "SKILL.md"
            if not path.exists():
                logger.warning("Skill '{}' not found at {}", slug, path)
                continue
            try:
                result[slug] = path.read_text(encoding="utf-8")
            except OSError as exc:
                logger.warning("Skill '{}' could not be read: {}", slug, exc)
        return result

    def build_guidance_block(self, slugs: list[str]) -> str:
        """Return a '## Project Guidance' markdown block from loaded skills, or ''."""
        bodies = self.load(slugs)
        if not bodies:
            return ""
        parts = ["## Project Guidance\n"]
        for slug, body in bodies.items():
            parts.append(f"### {slug}\n{body}\n")
        return "\n".join(parts)
