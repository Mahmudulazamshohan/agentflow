"""Pydantic message and output contracts for the agent swarm."""

from __future__ import annotations

from datetime import UTC, datetime

from pydantic import BaseModel, Field, field_validator, model_validator


from typing import Any


class AgentMessage(BaseModel):
    sender: str
    recipient: str
    payload: dict[str, object]
    timestamp: datetime = Field(default_factory=lambda: datetime.now(UTC))


class ResearchNotes(BaseModel):
    topic: str
    content: str
    sources: list[str] = Field(default_factory=list)
    # Structured sections parsed from researcher output (keyed by section name)
    sections: dict[str, str] = Field(default_factory=dict)


REQUIRED_SECTIONS = [
    "Overview",
    "Key Concepts",
    "Examples",
    "Best Practices",
    "References",
    "Summary",
]


class SectionFeedback(BaseModel):
    section: str
    issue: str
    suggestion: str


class CriticReport(BaseModel):
    score: float
    approved: bool
    feedback: str
    weak_sections: list[str] = Field(default_factory=list)
    section_feedback: list[SectionFeedback] = Field(default_factory=list)


class KnowledgeSection(BaseModel):
    title: str
    content: str


class FeatureDoc(BaseModel):
    """Full documentation for a single feature/component of the topic."""
    name: str
    description: str       # what it is, design goals, when to use it (100+ words)
    internals: str = ""    # how it works internally — data flow, algorithms, lifecycle (200+ words)
    configuration: str = "" # config keys, env vars, defaults, schemas — exact syntax
    examples: str = ""     # 2+ complete, annotated, production-ready code/config examples
    api_reference: str = "" # full API signatures, types, return values, error codes
    best_practices: str = "" # <best-practice> and <gotcha> tagged recommendations
    use_cases: str = ""    # 3+ concrete real-world use cases with trade-offs
    related_features: str = "" # links to related features/concepts in this KB


class KnowledgeBase(BaseModel):
    topic: str
    title: str
    slug: str = ""
    sections: list[KnowledgeSection]
    features: list[FeatureDoc] = Field(default_factory=list)
    generated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    model: str = ""
    swarm_version: str = "0.1.0"
    metadata: dict[str, Any] = Field(default_factory=dict)

    @model_validator(mode="after")
    def _derive_slug(self) -> "KnowledgeBase":
        if not self.slug:
            from src.orchestrator import slugify
            self.slug = slugify(self.title) or slugify(self.topic)
        return self

    @field_validator("sections")
    @classmethod
    def validate_sections(cls, v: list[KnowledgeSection]) -> list[KnowledgeSection]:
        titles = [s.title for s in v]
        if titles != REQUIRED_SECTIONS:
            raise ValueError(f"Sections must be exactly {REQUIRED_SECTIONS} in order, got {titles}")
        return v

    def to_markdown(self) -> str:
        """Render as markdown with YAML frontmatter and JSON-LD metadata."""
        import json

        lines = [
            "---",
            f"title: {self.title}",
            f"topic: {self.topic}",
            f"generated_at: {self.generated_at.isoformat()}",
            f"model: {self.model}",
            f"swarm_version: {self.swarm_version}",
            "---",
            "",
        ]

        # Build JSON-LD metadata dictionary
        metadata_dict = {
            "@context": "https://schema.org",
            "@type": "TechArticle",
            "headline": self.title,
            "subject": self.topic,
        }
        if self.metadata:
            metadata_dict.update(self.metadata)

        # Append machine-readable metadata block
        lines.append("<!-- Machine-Readable Structured Metadata -->")
        lines.append("<metadata>")
        lines.append(json.dumps(metadata_dict, indent=2))
        lines.append("</metadata>")
        lines.append("")

        for section in self.sections:
            lines.append(f"## {section.title}: {self.title}")
            lines.append("")
            lines.append(section.content)
            lines.append("")

        if self.features:
            lines.append("---")
            lines.append("")
            lines.append("## Feature Reference")
            lines.append("")
            for f in self.features:
                lines.append(f"### {f.name}")
                lines.append("")
                if f.description:
                    lines.append(f.description)
                    lines.append("")
                if f.internals:
                    lines.append("#### How It Works Internally")
                    lines.append("")
                    lines.append(f.internals)
                    lines.append("")
                if f.use_cases:
                    lines.append("#### Use Cases")
                    lines.append("")
                    lines.append(f.use_cases)
                    lines.append("")
                if f.configuration:
                    lines.append("#### Configuration")
                    lines.append("")
                    lines.append(f.configuration)
                    lines.append("")
                if f.api_reference:
                    lines.append("#### API Reference")
                    lines.append("")
                    lines.append(f.api_reference)
                    lines.append("")
                if f.examples:
                    lines.append("#### Examples")
                    lines.append("")
                    lines.append(f.examples)
                    lines.append("")
                if f.best_practices:
                    lines.append("#### Best Practices & Gotchas")
                    lines.append("")
                    lines.append(f.best_practices)
                    lines.append("")
                if f.related_features:
                    lines.append("#### Related Features")
                    lines.append("")
                    lines.append(f.related_features)
                    lines.append("")
                lines.append("---")
                lines.append("")

        return "\n".join(lines)
