"""Tests for skill registry and load_skill tool."""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml

from src.skills.registry import (
    SKILL_REGISTRY,
    Skill,
    discover_skills,
    get_skill,
    get_skill_prompt,
    list_skills,
)


@pytest.fixture(autouse=True)
def _clear_registry():
    """Clear skill registry before each test."""
    SKILL_REGISTRY.clear()
    yield
    SKILL_REGISTRY.clear()


def _make_skill(tmp_path: Path, name: str, **overrides) -> Path:
    """Helper: create a skill directory with skill.yaml."""
    skill_dir = tmp_path / name
    skill_dir.mkdir()
    data = {
        "name": name,
        "description": f"Test skill: {name}",
        "tags": ["test"],
        "prompt": f"You are in {name} mode.",
        "tools": [],
        **overrides,
    }
    (skill_dir / "skill.yaml").write_text(yaml.dump(data))
    return skill_dir


def test_discover_skills_finds_all(tmp_path: Path) -> None:
    _make_skill(tmp_path, "alpha")
    _make_skill(tmp_path, "beta")
    result = discover_skills(tmp_path)
    assert len(result) == 2
    assert "alpha" in result
    assert "beta" in result


def test_discover_skills_skips_hidden_dirs(tmp_path: Path) -> None:
    _make_skill(tmp_path, "visible")
    hidden = tmp_path / ".hidden"
    hidden.mkdir()
    (hidden / "skill.yaml").write_text(
        yaml.dump({"name": ".hidden", "description": "x", "prompt": "x"})
    )
    result = discover_skills(tmp_path)
    assert len(result) == 1
    assert "visible" in result


def test_discover_skills_skips_invalid_yaml(tmp_path: Path) -> None:
    skill_dir = tmp_path / "broken"
    skill_dir.mkdir()
    (skill_dir / "skill.yaml").write_text("not: [valid: yaml: {{")
    result = discover_skills(tmp_path)
    assert len(result) == 0


def test_get_skill_returns_none_for_missing() -> None:
    assert get_skill("nonexistent") is None


def test_get_skill_returns_registered(tmp_path: Path) -> None:
    _make_skill(tmp_path, "myskill", tags=["a", "b"])
    discover_skills(tmp_path)
    skill = get_skill("myskill")
    assert skill is not None
    assert skill.name == "myskill"
    assert skill.tags == ["a", "b"]


def test_get_skill_prompt(tmp_path: Path) -> None:
    _make_skill(tmp_path, "test_prompt", prompt="Do the thing.")
    discover_skills(tmp_path)
    prompt = get_skill_prompt("test_prompt")
    assert prompt == "Do the thing."


def test_list_skills_format(tmp_path: Path) -> None:
    _make_skill(tmp_path, "s1", tools=["web_search"])
    _make_skill(tmp_path, "s2")
    discover_skills(tmp_path)
    result = list_skills()
    assert len(result) == 2
    assert all("name" in s and "description" in s and "tags" in s for s in result)
    s1 = next(s for s in result if s["name"] == "s1")
    assert s1["tools"] == ["web_search"]


def test_skill_model_validation() -> None:
    skill = Skill(name="x", description="d", prompt="p")
    assert skill.tags == []
    assert skill.tools == []
    assert skill.sub_skills == []


def test_load_skill_tool_list(tmp_path: Path) -> None:
    _make_skill(tmp_path, "foo")
    discover_skills(tmp_path)
    from src.tools.load_skill import load_skill

    result = load_skill.invoke("list")
    assert "foo" in result
    assert "Test skill: foo" in result


def test_load_skill_tool_activate(tmp_path: Path) -> None:
    _make_skill(tmp_path, "bar", prompt="BAR MODE ACTIVE")
    discover_skills(tmp_path)
    from src.tools.load_skill import load_skill

    result = load_skill.invoke("bar")
    assert "[Skill Activated: bar]" in result
    assert "BAR MODE ACTIVE" in result


def test_load_skill_tool_not_found(tmp_path: Path) -> None:
    discover_skills(tmp_path)
    from src.tools.load_skill import load_skill

    result = load_skill.invoke("nope")
    assert "not found" in result
