"""SwarmState — LangGraph shared state TypedDict."""

from __future__ import annotations

from typing import TypedDict

from src.models import CriticReport, KnowledgeBase, ResearchNotes


class SwarmState(TypedDict, total=False):
    topic: str
    research_notes: ResearchNotes | None
    knowledge_base: KnowledgeBase | None
    previous_knowledge_base: KnowledgeBase | None  # KB from the previous writer pass (for critic comparison)
    critic_report: CriticReport | None
    critic_retries: int
    writer_feedback: str
    run_id: str

