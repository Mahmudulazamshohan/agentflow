"""Researcher agent — gathers facts and definitions on a topic."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.runnables import Runnable
from loguru import logger

from src.agents.base import Agent, AgentContext, AgentOutput
from src.models import ResearchNotes
from src.registry import register_agent

_PROMPT_TEXT = (Path(__file__).parent.parent / "prompts" / "researcher.j2").read_text()

_SECTION_HEADERS = {
    "architecture & terminology": "architecture",
    "apis & configuration": "apis",
    "gotchas & limits": "gotchas",
    "best practices & alternatives": "best_practices",
    "metadata & dependencies": "metadata",
    "references": "references",
    "identified features": "identified_features",
}


def _parse_sections(text: str) -> dict[str, str]:
    """Extract ### sections from researcher markdown output.

    Sections starting with 'Feature: ' are stored under 'feature:<name>' keys
    so the writer can use per-feature research for generating FeatureDoc entries.
    """
    sections: dict[str, str] = {}
    current_key: str | None = None
    current_lines: list[str] = []

    section_heading_re = re.compile(r"^#{3,6}\s+(.+?)\s*$")

    for line in text.splitlines():
        heading_match = section_heading_re.match(line)
        if heading_match:
            if current_key:
                sections[current_key] = "\n".join(current_lines).strip()
            header = heading_match.group(1).strip()
            header_lower = header.lower()

            if header_lower.startswith("feature:"):
                # Per-feature section: key = "feature:<name>"
                feature_name = header[8:].strip()
                current_key = f"feature:{feature_name}"
            else:
                current_key = next(
                    (v for k, v in _SECTION_HEADERS.items() if k in header_lower),
                    header_lower,
                )
            current_lines = []
        else:
            if current_key is not None:
                current_lines.append(line)

    if current_key:
        sections[current_key] = "\n".join(current_lines).strip()

    return sections


@register_agent("researcher")
class Researcher(Agent):
    name = "researcher"

    def build_chain(self) -> Runnable[dict[str, Any], Any]:
        prompt = ChatPromptTemplate.from_messages(
            [
                ("system", self.build_system_message()),
                ("human", "{prompt_text}"),
            ]
        )
        return prompt | self._llm | StrOutputParser()

    def get_chain_inputs(self, context: AgentContext) -> dict[str, Any]:
        from jinja2 import Template

        rendered = Template(_PROMPT_TEXT).render(
            topic=context["topic"],
            num_ctx=self._config.model.num_ctx,
        )
        return {"prompt_text": rendered}

    def process_output(self, output: Any, context: AgentContext) -> AgentOutput:  # noqa: ANN401
        content = str(output)

        # Detect placeholder KB JSON: model skipped tool calls and echoed stubs
        _placeholder_re = re.compile(
            r'"content"\s*:\s*"(?:overview|key concepts|examples|best practices|references|summary)'
            r' content for .+?"',
            re.IGNORECASE,
        )
        if _placeholder_re.search(content):
            logger.warning(
                "[researcher] output looks like placeholder KB JSON ({} bytes) — "
                "model likely made 0 tool calls. Research memory will be empty; "
                "writer will have no feature data to expand on. "
                "Consider a model with stronger tool-calling (e.g. qwen3:14b).",
                len(content),
            )

        if len(content.strip()) < 300:
            logger.warning(
                "[researcher] output suspiciously short ({} bytes) — "
                "model may have skipped research. Writer will produce shallow output.",
                len(content),
            )

        sections = _parse_sections(content)
        return AgentOutput(
            research_notes=ResearchNotes(
                topic=str(context["topic"]),
                content=content,
                sections=sections,
            )
        )
