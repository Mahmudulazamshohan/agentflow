"""Orchestrator — health-check, compile graph, run topics, write KB files."""

from __future__ import annotations

import asyncio
import re
import sys
import time
import unicodedata
import uuid
from urllib.parse import urlparse
from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any

from loguru import logger

from src.config import SwarmConfig
from src.models import KnowledgeBase
from src.ollama_utils import ollama_health_check
from src.pipeline.builder import build as build_pipeline
from src.pipeline.state import SwarmState
from src.server.event_bus import EventBus
from src.server.events import PipelineCompleteEvent, PipelineStartEvent
from src.skills import SkillLoader


def _write_md(path: Path, heading: str, kb_title: str, content: str) -> None:
    """Write a single markdown file with a standard heading."""
    if not content.strip():
        return
    path.write_text(f"# {heading}\n\n> Part of: {kb_title}\n\n{content}\n", encoding="utf-8")


class FileConflictError(Exception):
    def __init__(self, path: Path) -> None:
        super().__init__(f"Output exists: {path} (use --force to overwrite)")
        self.path = path


class SlugifyError(Exception):
    pass


_STOP_WORDS = frozenset(
    "a an the and or but in on at to for of with by from is are was were be been"
    " this that these those it its".split()
)
_MAX_SLUG_LEN = 60


def _extract_meaningful_text(text: str) -> tuple[str, bool]:
    """Return (text, is_url_derived). URL-derived text skips stop-word pruning."""
    stripped = text.strip()
    try:
        parsed = urlparse(stripped)
        if parsed.scheme in ("http", "https") and parsed.netloc:
            path = parsed.path.rstrip("/")
            segments = [re.sub(r"\.[a-z]{2,5}$", "", s) for s in path.split("/") if len(s) > 1]
            segments = [s for s in segments if s]
            if segments:
                return segments[-1].replace("-", " ").replace("_", " "), True
            return parsed.netloc.split(".")[0], True
    except Exception:
        pass
    return stripped, False


def slugify(text: str) -> str:
    """Lowercase kebab-case ASCII slug with stop-word pruning and URL awareness."""
    meaningful, is_url = _extract_meaningful_text(text)
    normalized = unicodedata.normalize("NFKD", meaningful)
    ascii_text = normalized.encode("ascii", "ignore").decode("ascii").lower()
    ascii_text = re.sub(r"[^a-z0-9\s-]", " ", ascii_text)
    words = ascii_text.split()
    if not is_url:
        words = [w for w in words if w not in _STOP_WORDS] or words
    slug = re.sub(r"-{2,}", "-", "-".join(words)).strip("-")
    if len(slug) > _MAX_SLUG_LEN:
        slug = slug[:_MAX_SLUG_LEN].rsplit("-", 1)[0]
    return slug or "topic"


class Orchestrator:
    def __init__(
        self,
        config: SwarmConfig,
        skill_loader: SkillLoader | None = None,
        checkpointer: object | None = None,
    ) -> None:
        self._config = config
        self._skill_loader = skill_loader or SkillLoader(config.skills_dir)
        self._semaphore = asyncio.Semaphore(config.runtime.max_concurrent_calls)
        self._checkpointer = checkpointer
        self._graph: Any = None

    def _ensure_graph(self) -> Any:
        if self._graph is None:
            self._graph = build_pipeline(
                self._config, self._skill_loader, checkpointer=self._checkpointer
            )
        return self._graph

    def _pipeline_stages(self) -> list[str]:
        stages = ["researcher"] if self._config.agents.researcher.enabled else []
        stages.append("writer")
        if self._config.agents.critic.enabled:
            stages.append("critic")
        return stages

    def _output_dir(self, kb_slug: str) -> Path:
        """Return the run subfolder: kb/{slug}/"""
        return Path(self._config.output.dir) / kb_slug

    def _make_initial_state(self, topic: str, run_id: str) -> SwarmState:
        return {
            "topic": topic,
            "research_notes": None,
            "knowledge_base": None,
            "run_id": run_id,
        }

    def _emit_pipeline_start(self, bus: EventBus, run_id: str, topic: str) -> None:
        bus.emit(
            "pipeline:start",
            PipelineStartEvent(
                run_id=run_id,
                topic=topic,
                model_name=self._config.model.name,
                pipeline_stages=self._pipeline_stages(),
            ),
        )

    def _write_kb(self, kb: KnowledgeBase, topic: str) -> Path:
        run_dir = self._output_dir(kb.slug)
        main_path = run_dir / "main.md"
        refs_dir = run_dir / "references"

        if main_path.exists() and not self._config.output.force:
            raise FileConflictError(main_path)

        run_dir.mkdir(parents=True, exist_ok=True)
        refs_dir.mkdir(exist_ok=True)

        # Full KB as main.md
        main_path.write_text(kb.to_markdown(), encoding="utf-8")

        # Per-feature subfolders: references/{feature-slug}/
        for feature in kb.features:
            feat_dir = refs_dir / slugify(feature.name)
            feat_dir.mkdir(exist_ok=True)

            # index.md — overview + internals + use cases + related
            index_content = ""
            if feature.description:
                index_content += f"## Description\n\n{feature.description}\n\n"
            if feature.internals:
                index_content += f"## How It Works Internally\n\n{feature.internals}\n\n"
            if feature.use_cases:
                index_content += f"## Use Cases\n\n{feature.use_cases}\n\n"
            if feature.related_features:
                index_content += f"## Related Features\n\n{feature.related_features}\n"
            _write_md(feat_dir / "index.md", feature.name, kb.title, index_content.strip())

            # examples.md — code examples
            _write_md(feat_dir / "examples.md", f"{feature.name} — Examples", kb.title, feature.examples)

            # api.md — api reference + configuration
            api_content = ""
            if feature.api_reference:
                api_content += f"## API Reference\n\n{feature.api_reference}\n\n"
            if feature.configuration:
                api_content += f"## Configuration\n\n{feature.configuration}\n"
            _write_md(feat_dir / "api.md", f"{feature.name} — API & Configuration", kb.title, api_content.strip())

            # best-practices.md — best practices
            _write_md(feat_dir / "best-practices.md", f"{feature.name} — Best Practices", kb.title, feature.best_practices)

        logger.info(
            "Wrote KB to {} ({} features)",
            run_dir,
            len(kb.features),
        )
        return main_path

    async def stream_topic(
        self, topic: str, run_id: str | None = None
    ) -> AsyncIterator[tuple[str, dict[str, object]]]:
        """Stream (node_name, partial_state) updates via LangGraph graph.astream()."""
        graph = self._ensure_graph()
        run_id = run_id or uuid.uuid4().hex[:12]
        bus = EventBus()
        initial = self._make_initial_state(topic, run_id)
        self._emit_pipeline_start(bus, run_id, topic)

        t0 = time.monotonic()
        accumulated: dict[str, object] = {}
        async with self._semaphore:
            logger.info("Streaming pipeline for topic: '{}'", topic)
            run_config = {"configurable": {"thread_id": run_id}}
            async for chunk in graph.astream(initial, config=run_config):
                for node_name, partial in chunk.items():
                    accumulated.update(partial)
                    yield node_name, dict(partial)

        kb = accumulated.get("knowledge_base")
        if not isinstance(kb, KnowledgeBase):
            raise RuntimeError(f"Pipeline produced no KnowledgeBase for topic '{topic}'")

        out_path = self._write_kb(kb, topic)

        bus.emit(
            "pipeline:complete",
            PipelineCompleteEvent(
                run_id=run_id,
                output_path=str(out_path),
                total_duration_ms=(time.monotonic() - t0) * 1000,
            ),
        )

        yield "__done__", {"output_path": str(out_path)}

    async def _run_topic(self, topic: str) -> Path:
        graph = self._ensure_graph()
        run_id = uuid.uuid4().hex[:12]
        bus = EventBus()
        initial = self._make_initial_state(topic, run_id)
        self._emit_pipeline_start(bus, run_id, topic)

        t0 = time.monotonic()
        async with self._semaphore:
            logger.info("Starting pipeline for topic: '{}'", topic)
            run_config = {"configurable": {"thread_id": run_id}}
            result: SwarmState = await graph.ainvoke(initial, config=run_config)

        kb = result.get("knowledge_base")
        if not isinstance(kb, KnowledgeBase):
            raise RuntimeError(f"Pipeline produced no KnowledgeBase for topic '{topic}'")

        out_path = self._write_kb(kb, topic)

        bus.emit(
            "pipeline:complete",
            PipelineCompleteEvent(
                run_id=run_id,
                output_path=str(out_path),
                total_duration_ms=(time.monotonic() - t0) * 1000,
            ),
        )

        return out_path

    async def generate(self, topics: list[str]) -> list[Path]:
        if self._config.provider == "ollama":
            alive = await ollama_health_check(self._config.ollama.base_url)
            if not alive:
                logger.error(
                    "Ollama daemon unreachable at {}. Start it with: ollama serve",
                    self._config.ollama.base_url,
                )
                sys.exit(2)

        paths: list[Path] = []
        try:
            for topic in topics:
                path = await self._run_topic(topic)
                paths.append(path)
        except (KeyboardInterrupt, asyncio.CancelledError):
            logger.warning("Interrupted — shutting down")
            sys.exit(130)

        return paths

    async def close(self) -> None:
        pass
