"""Critic agent — scores KnowledgeBase quality and emits CriticReport."""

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
from src.models import CriticReport, SectionFeedback
from src.registry import register_agent

_PROMPT_TEXT = (Path(__file__).parent.parent / "prompts" / "critic.j2").read_text()

_SCORE_RE = re.compile(r'"score"\s*:\s*([0-9]*\.?[0-9]+)')
_APPROVED_RE = re.compile(r'"approved"\s*:\s*(true|false)')
_FEEDBACK_RE = re.compile(r'"feedback"\s*:\s*"((?:[^"\\]|\\.)*)"')


@register_agent("critic")
class Critic(Agent):
    name = "critic"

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

        kb = context.get("knowledge_base")
        kb_content = kb.to_markdown() if kb else ""
        rendered = Template(_PROMPT_TEXT).render(
            topic=context["topic"],
            kb_content=kb_content,
        )
        return {"prompt_text": rendered}

    def process_output(self, output: Any, context: AgentContext) -> AgentOutput:
        raw = str(output).strip()
        raw = re.sub(r"<think>.*?</think>", "", raw, flags=re.DOTALL).strip()

        if raw.startswith("```"):
            lines = raw.splitlines()
            raw = "\n".join(lines[1:-1] if lines[-1].strip() == "```" else lines[1:])

        json_match = re.search(r"\{[\s\S]*\}", raw)
        if json_match:
            raw = json_match.group(0)

        try:
            data = json.loads(raw)
            score = float(data["score"])
            threshold = self._config.critic.threshold
            raw_sf = data.get("section_feedback", [])
            section_feedback = [
                SectionFeedback(
                    section=str(sf.get("section", "")),
                    issue=str(sf.get("issue", "")),
                    suggestion=str(sf.get("suggestion", "")),
                )
                for sf in raw_sf
                if isinstance(sf, dict)
            ]
            report = CriticReport(
                score=score,
                approved=bool(data.get("approved", score >= threshold)),
                feedback=str(data.get("feedback", "")),
                weak_sections=list(data.get("weak_sections", [])),
                section_feedback=section_feedback,
            )
        except (json.JSONDecodeError, KeyError, ValueError) as exc:
            logger.warning("[critic] JSON parse failed ({}), using regex fallback", exc)
            score_m = _SCORE_RE.search(raw)
            approved_m = _APPROVED_RE.search(raw)
            feedback_m = _FEEDBACK_RE.search(raw)
            score = float(score_m.group(1)) if score_m else 0.5
            threshold = self._config.critic.threshold
            approved = approved_m.group(1) == "true" if approved_m else score >= threshold
            feedback = feedback_m.group(1) if feedback_m else raw[:300]
            report = CriticReport(score=score, approved=approved, feedback=feedback)

        logger.info("[critic] score={:.2f} approved={}", report.score, report.approved)
        return AgentOutput(critic_report=report)
