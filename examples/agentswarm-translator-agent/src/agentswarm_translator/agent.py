"""Example translator agent — translates KB content to a target language."""

from __future__ import annotations

from typing import Any

from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.runnables import Runnable

from src.agents.base import Agent, AgentContext, AgentOutput
from src.registry import register_agent


@register_agent("translator")
class TranslatorAgent(Agent):
    """Translates the synthesis draft to a configured target language."""

    name = "translator"

    def build_chain(self) -> Runnable[dict[str, Any], Any]:
        prompt = ChatPromptTemplate.from_messages([
            ("system", self.build_system_message()),
            ("human", "{prompt_text}"),
        ])
        return prompt | self._llm | StrOutputParser()

    def get_chain_inputs(self, context: AgentContext) -> dict[str, Any]:
        language = context.get("language", "Spanish")
        draft = context.get("synthesis_draft")
        content = draft.content if draft else ""
        prompt_text = (
            f"Translate the following knowledge-base content to {language}.\n"
            f"Preserve all markdown structure and headings.\n\n"
            f"{content}"
        )
        return {"prompt_text": prompt_text}

    def process_output(self, output: Any, context: AgentContext) -> AgentOutput:
        from src.models import SynthesisDraft

        original = context["synthesis_draft"]
        translated = SynthesisDraft(
            topic=original.topic,
            content=str(output),
            prior_critiques=original.prior_critiques,
        )
        return AgentOutput(synthesis_draft=translated)
