"""load_skill tool — allows agents to activate skills on-demand."""

from __future__ import annotations

from langchain_core.tools import tool

from src.skills.registry import get_skill_prompt, list_skills
from src.tools.registry import register_tool


@tool("load_skill")
def load_skill(skill_name: str) -> str:
    """Load a specialized skill prompt to augment your capabilities.

    Use this tool when you need specialized expertise for a particular task.
    Call with a skill name to receive the skill's prompt and guidelines.

    Available skills can be discovered by calling with skill_name="list".
    """
    if skill_name == "list":
        skills = list_skills()
        if not skills:
            return "No skills available."
        lines = ["Available skills:"]
        for s in skills:
            lines.append(f"  - {s['name']}: {s['description']}")
        return "\n".join(lines)

    prompt = get_skill_prompt(skill_name)
    if prompt is None:
        available = [s["name"] for s in list_skills()]
        return f"Skill '{skill_name}' not found. Available: {available}"

    return f"[Skill Activated: {skill_name}]\n\n{prompt}"


register_tool(load_skill)
