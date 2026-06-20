"""Writer agent — renders final KnowledgeBase from LLM output via Jinja2 template."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.runnables import Runnable
from loguru import logger

from src.agents.base import Agent, AgentContext, AgentOutput
from src.memory.provider import get_memory_store
from src.models import FeatureDoc, KnowledgeBase, KnowledgeSection
from src.registry import register_agent

_PROMPT_TEXT = (Path(__file__).parent.parent / "prompts" / "writer.j2").read_text()


@register_agent("writer")
class Writer(Agent):
    name = "writer"

    def build_chain(self) -> Runnable[dict[str, Any], Any]:
        prompt = ChatPromptTemplate.from_messages(
            [
                ("system", self.build_system_message()),
                ("human", "{prompt_text}"),
            ]
        )
        return prompt | self._llm | StrOutputParser()

    # Max chars injected into writer prompt from research.
    # Set high so writer can generate features even when memory recall returns nothing
    # (e.g. when the researcher model skipped tool calls and saved nothing to memory).
    _RESEARCH_CONTENT_LIMIT = 12000
    _FEATURE_SECTION_LIMIT = 2000  # per feature; use recall_memory for additional detail

    def get_chain_inputs(self, context: AgentContext) -> dict[str, Any]:
        from jinja2 import Template

        research = context.get("research_notes")
        research_content = research.content if research else ""

        if len(research_content) > self._RESEARCH_CONTENT_LIMIT:
            research_content = (
                research_content[: self._RESEARCH_CONTENT_LIMIT]
                + "\n\n[... truncated — "
                + f"{len(research.content) - self._RESEARCH_CONTENT_LIMIT} chars omitted."
                " Use recall_memory(namespace='research') to access full details ...]"
            )

        feature_sections = {}
        for k, v in (research.sections if research else {}).items():
            if k.startswith("feature:"):
                name = k[8:]
                summary = v[: self._FEATURE_SECTION_LIMIT]
                if len(v) > self._FEATURE_SECTION_LIMIT:
                    summary += (
                        "\n[... use "
                        f"recall_memory(query='feature:{name}', namespace='research') "
                        "for full details ...]"
                    )
                feature_sections[name] = summary

        critic_report = context.get("critic_report")
        section_feedback = critic_report.section_feedback if critic_report else []
        rendered = Template(_PROMPT_TEXT).render(
            topic=context["topic"],
            research_content=research_content,
            feature_sections=feature_sections,
            writer_feedback=context.get("writer_feedback", ""),
            section_feedback=section_feedback,
        )
        return {"prompt_text": rendered}

    def process_output(self, output: Any, context: AgentContext) -> AgentOutput:  # noqa: ANN401
        raw = str(output).strip()
        logger.debug("[writer] raw output length={}, first 200 chars: {}", len(raw), raw[:200])

        # Strip <think>...</think> blocks (Qwen3, DeepSeek, etc.)
        text = re.sub(r"<think>.*?</think>", "", raw, flags=re.DOTALL).strip()

        # If stripping think tags removed everything, the JSON may be inside them
        if not text and raw:
            think_match = re.search(r"<think>(.*?)</think>", raw, flags=re.DOTALL)
            if think_match:
                text = think_match.group(1).strip()
                logger.debug("[writer] extracted content from inside <think> tags")

        # Strip markdown code fences
        if text.startswith("```"):
            lines = text.splitlines()
            text = "\n".join(lines[1:-1] if lines[-1].strip() == "```" else lines[1:])

        # Try to extract JSON object if there's preamble text
        json_match = re.search(r"\{[\s\S]*\}", text)
        if json_match:
            text = json_match.group(0)

        try:
            data = json.loads(text)

            # Detect placeholder output: section content looks like "X content for Y."
            # This happens when the LLM skips tool calls and echoes back stubs.
            _placeholder_pattern = re.compile(
                r"^\s*(overview|key concepts|examples|best practices|references|summary)"
                r" content for .+\.\s*$",
                re.IGNORECASE,
            )
            all_sections_are_placeholders = data.get("sections") and all(
                _placeholder_pattern.match(s.get("content", ""))
                for s in data.get("sections", [])
                if isinstance(s, dict)
            )
            if all_sections_are_placeholders:
                logger.warning(
                    "[writer] output appears to be placeholder stubs — "
                    "model skipped tool calls. Falling back to markdown parser."
                )
                research = context.get("research_notes")
                kb = self._parse_markdown_fallback(
                    raw,
                    str(context["topic"]),
                    research_sections=research.sections if research else {},
                    research_content=research.content if research else "",
                )
                logger.info(
                    "[writer] produced KB (placeholder fallback): {} sections, {} features",
                    len(kb.sections),
                    len(kb.features),
                )
                return AgentOutput(knowledge_base=kb)

            sections = [
                KnowledgeSection(title=s["title"], content=s["content"]) for s in data["sections"]
            ]
            features = [
                FeatureDoc(
                    name=f["name"],
                    description=f.get("description", ""),
                    internals=f.get("internals", ""),
                    configuration=f.get("configuration", ""),
                    examples=f.get("examples", ""),
                    api_reference=f.get("api_reference", ""),
                    best_practices=f.get("best_practices", ""),
                    use_cases=f.get("use_cases", ""),
                    related_features=f.get("related_features", ""),
                )
                for f in data.get("features", [])
                if isinstance(f, dict) and f.get("name")
            ]
            kb = KnowledgeBase(
                topic=str(context["topic"]),
                title=data.get("title", str(context["topic"])),
                slug=data.get("slug", ""),
                sections=sections,
                features=features,
                model=self._config.model.name,
                metadata=data.get("metadata", {}),
            )
        except (json.JSONDecodeError, KeyError, ValueError) as exc:
            logger.warning(
                "[writer] JSON parsing or validation failed ({}), "
                "running robust markdown fallback parser",
                exc,
            )
            research = context.get("research_notes")
            kb = self._parse_markdown_fallback(
                raw,
                str(context["topic"]),
                research_sections=research.sections if research else {},
                research_content=research.content if research else "",
            )

        logger.info(
            "[writer] produced KB: {} sections, {} features",
            len(kb.sections),
            len(kb.features),
        )
        if not kb.features:
            logger.warning(
                "[writer] KB has 0 features — references/ will be empty. "
                "Model likely returned minimal/placeholder JSON. "
                "Check writer_response.txt in the run log for details."
            )
        return AgentOutput(knowledge_base=kb)

    def _parse_markdown_fallback(
        self,
        text: str,
        topic: str,
        research_sections: dict[str, str] | None = None,
        research_content: str = "",
    ) -> KnowledgeBase:
        # Extract title from first line starting with #
        title = topic
        for line in text.splitlines():
            if line.startswith("# "):
                title = line[2:].strip()
                break

        sections_dict: dict[str, list[str]] = {}
        current_header = None
        current_content: list[str] = []

        for line in text.splitlines():
            if line.startswith("## "):
                if current_header:
                    sections_dict[current_header] = current_content
                header_name = line[3:].strip().lower()
                current_header = header_name
                current_content = []
            elif line.startswith("# "):
                continue
            else:
                if current_header is not None:
                    current_content.append(line)
                else:
                    if line.strip():
                        current_content.append(line)

        if current_header:
            sections_dict[current_header] = current_content

        mapped_sections = []

        def get_content_for_keys(keys: list[str]) -> str:
            for k in keys:
                for sk in sections_dict:
                    if k in sk:
                        return "\n".join(sections_dict[sk]).strip()
            return ""

        overview_content = get_content_for_keys(["overview", "introduction", "1."])
        if not overview_content and sections_dict:
            first_key = list(sections_dict.keys())[0]
            overview_content = "\n".join(sections_dict[first_key]).strip()

        key_concepts = get_content_for_keys(["concept", "architecture", "mechanics", "2."])
        examples = get_content_for_keys(["example", "code", "3."])
        best_practices = get_content_for_keys(
            ["practice", "performance", "scaling", "security", "4.", "5."]
        )
        references = get_content_for_keys(["reference", "source", "link", "6."])
        summary = get_content_for_keys(["summary", "conclusion"])

        if not overview_content:
            overview_content = f"Overview of {topic}."
        if not key_concepts:
            key_concepts = f"Key concepts related to {topic}."
        if not examples:
            examples = f"Practical code examples for {topic}."
        if not best_practices:
            best_practices = f"Best practices and guidelines for {topic}."
        if not references:
            references = f"References and resources for further learning on {topic}."
        if not summary:
            summary = f"Summary of key points regarding {topic}."

        mapped_sections.append(KnowledgeSection(title="Overview", content=overview_content))
        mapped_sections.append(KnowledgeSection(title="Key Concepts", content=key_concepts))
        mapped_sections.append(KnowledgeSection(title="Examples", content=examples))
        mapped_sections.append(KnowledgeSection(title="Best Practices", content=best_practices))
        mapped_sections.append(KnowledgeSection(title="References", content=references))
        mapped_sections.append(KnowledgeSection(title="Summary", content=summary))

        # Extract FeatureDoc stubs from researcher's per-feature sections. These
        # preserve reference file generation when a weak model returns invalid
        # writer JSON and we have to fall back to markdown parsing.
        feature_sections = dict(research_sections or {})
        if not any(key.startswith("feature:") for key in feature_sections) and research_content:
            feature_sections.update(self._extract_feature_sections_from_research(research_content))
        if not any(key.startswith("feature:") for key in feature_sections):
            feature_sections.update(self._load_feature_sections_from_memory())

        features: list[FeatureDoc] = []
        for key, content in feature_sections.items():
            if key.startswith("feature:"):
                name = key[8:].strip()
                if name:
                    features.append(
                        FeatureDoc(
                            name=name,
                            description=content[:2000] if content else f"Feature: {name}",
                        )
                    )

        if not features:
            logger.warning(
                "[writer] markdown fallback produced 0 features — "
                "references/ will be empty. Raw output length={}. "
                "Consider a model with stronger tool-calling.",
                len(text),
            )

        return KnowledgeBase(
            topic=topic,
            title=title,
            sections=mapped_sections,
            features=features,
            model=self._config.model.name,
        )

    def _extract_feature_sections_from_research(self, research_content: str) -> dict[str, str]:
        """Parse feature blocks from raw researcher markdown as a defensive fallback."""
        sections: dict[str, str] = {}
        current_key: str | None = None
        current_lines: list[str] = []
        heading_re = re.compile(r"^#{3,6}\s+(.+?)\s*$")

        for line in research_content.splitlines():
            heading_match = heading_re.match(line)
            if heading_match:
                if current_key:
                    sections[current_key] = "\n".join(current_lines).strip()
                header = heading_match.group(1).strip()
                if header.lower().startswith("feature:"):
                    current_key = f"feature:{header[8:].strip()}"
                    current_lines = []
                    continue
                current_key = None
                current_lines = []
                continue

            if current_key is not None:
                current_lines.append(line)

        if current_key:
            sections[current_key] = "\n".join(current_lines).strip()

        return sections

    def _load_feature_sections_from_memory(self) -> dict[str, str]:
        """Recover feature sections from saved research memory when final notes are empty."""
        try:
            store = get_memory_store()
            items = store.search(("research",), query=None, limit=20)
        except Exception as exc:
            logger.warning("[writer] could not load research memory fallback: {}", exc)
            return {}

        sections: dict[str, str] = {}
        for item in items:
            key = str(getattr(item, "key", ""))
            if not key.startswith("feature:"):
                continue
            value = getattr(item, "value", {})
            content = value.get("content", "") if isinstance(value, dict) else ""
            if content:
                sections[key] = str(content)

        if sections:
            logger.info(
                "[writer] recovered {} feature section(s) from research memory fallback",
                len(sections),
            )
        return sections
