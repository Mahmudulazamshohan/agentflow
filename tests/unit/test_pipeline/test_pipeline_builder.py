"""Unit tests for PipelineBuilder and quality gate."""

from __future__ import annotations

from src.config import SwarmConfig
from src.pipeline.builder import build as build_pipeline
from src.skills import SkillLoader


def test_build_returns_compiled_graph(tmp_path) -> None:
    from langgraph.pregel import Pregel

    cfg = SwarmConfig()
    skill_loader = SkillLoader(skills_dir=tmp_path)
    graph = build_pipeline(cfg, skill_loader)
    assert graph is not None
    assert isinstance(graph, Pregel)
