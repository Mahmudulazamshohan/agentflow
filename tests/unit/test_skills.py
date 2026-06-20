"""Tests for SkillLoader."""

from __future__ import annotations

from pathlib import Path

import pytest

from src.skills import SkillLoader


def test_load_existing_skill(tmp_path: Path) -> None:
    skill_dir = tmp_path / "clean-code"
    skill_dir.mkdir()
    (skill_dir / "SKILL.md").write_text("# Clean Code\nDo good things.")
    loader = SkillLoader(skills_dir=tmp_path)
    result = loader.load(["clean-code"])
    assert "clean-code" in result
    assert "Clean Code" in result["clean-code"]


def test_missing_skill_warns_and_skips(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    loader = SkillLoader(skills_dir=tmp_path)
    import logging

    with caplog.at_level(logging.WARNING):
        result = loader.load(["nonexistent"])
    assert result == {}
    assert "nonexistent" in caplog.text


def test_skills_dir_override_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    skill_dir = tmp_path / "python"
    skill_dir.mkdir()
    (skill_dir / "SKILL.md").write_text("# Python best practices")
    monkeypatch.setenv("AGENTFLOW_SKILLS_DIR", str(tmp_path))
    from src.config import load_config

    cfg = load_config()
    loader = SkillLoader(skills_dir=cfg.skills_dir)
    result = loader.load(["python"])
    assert "python" in result


def test_build_guidance_block(tmp_path: Path) -> None:
    (tmp_path / "python").mkdir()
    (tmp_path / "python" / "SKILL.md").write_text("Use type hints.")
    loader = SkillLoader(skills_dir=tmp_path)
    block = loader.build_guidance_block(["python"])
    assert "## Project Guidance" in block
    assert "Use type hints" in block


def test_empty_slugs_returns_empty_block(tmp_path: Path) -> None:
    loader = SkillLoader(skills_dir=tmp_path)
    assert loader.build_guidance_block([]) == ""
