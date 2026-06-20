"""Unit tests for the CLI via typer.testing.CliRunner."""

from __future__ import annotations

import json
from pathlib import Path

from typer.testing import CliRunner

from src.cli import app
from src.models import REQUIRED_SECTIONS

runner = CliRunner()


def _writer_json(topic: str = "topic") -> str:
    return json.dumps(
        {
            "title": f"{topic} Guide",
            "sections": [{"title": t, "content": f"Content for {t}."} for t in REQUIRED_SECTIONS],
        }
    )


def test_generate_dry_run(tmp_path: Path) -> None:
    result = runner.invoke(app, ["generate", "Python asyncio", "--dry-run"])
    assert result.exit_code == 0
    assert "Dry Run" in result.output or "Adapter" in result.output


def test_generate_dry_run_shows_planned_path(tmp_path: Path) -> None:
    result = runner.invoke(app, ["generate", "Python asyncio", "--dry-run"])
    assert "python-asyncio" in result.output


def test_generate_invalid_config_exits_1(tmp_path: Path) -> None:
    bad_cfg = tmp_path / "bad.yaml"
    bad_cfg.write_text("critic:\n  threshold: 99\n")
    result = runner.invoke(app, ["generate", "topic", "--config", str(bad_cfg)])
    assert result.exit_code == 1


def test_configure_creates_file(tmp_path: Path) -> None:
    out = tmp_path / "config.yaml"
    result = runner.invoke(
        app,
        ["configure", "--output", str(out)],
        input="qwen3:27b\nhttp://localhost:11434\n./kb\n",
    )
    assert result.exit_code == 0
    assert out.exists()
    content = out.read_text()
    assert "qwen3:27b" in content


def test_configure_prompts_before_overwrite(tmp_path: Path) -> None:
    out = tmp_path / "config.yaml"
    out.write_text("existing: true\n")
    # Send 'n' to decline overwrite
    result = runner.invoke(
        app,
        ["configure", "--output", str(out)],
        input="n\n",
    )
    assert result.exit_code == 0
    assert "Aborted" in result.output
    assert "existing: true" in out.read_text()
