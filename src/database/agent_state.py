"""SQLAlchemy model for pipeline AgentState execution."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    String,
    Text,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.database.base import JSON_TYPE, Base

if TYPE_CHECKING:
    from src.database.run import Run

AGENT_STATUSES = ("idle", "active", "completed", "error")


class AgentState(Base):
    """Tracks the execution state of one agent within a pipeline run."""

    __tablename__ = "agent_states"
    __table_args__ = (
        CheckConstraint(
            f"status IN ({', '.join(repr(s) for s in AGENT_STATUSES)})",
            name="valid_status",
        ),
        CheckConstraint(
            "duration_ms IS NULL OR duration_ms >= 0",
            name="duration_non_negative",
        ),
    )

    # --- Composite primary key ----------------------------------------------
    run_id: Mapped[str] = mapped_column(
        String(12),
        ForeignKey("runs.run_id", ondelete="CASCADE"),
        primary_key=True,
    )
    name: Mapped[str] = mapped_column(
        String(100),
        primary_key=True,
    )

    # --- Core fields --------------------------------------------------------
    status: Mapped[str] = mapped_column(String(50), nullable=False)
    start_time: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    duration_ms: Mapped[float | None] = mapped_column(Float, nullable=True)
    prompt_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    output_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    model_name: Mapped[str | None] = mapped_column(String(255), nullable=True)

    # --- Structured data ----------------------------------------------------
    tools: Mapped[list[str]] = mapped_column(
        JSON_TYPE,
        nullable=True,
        default=list,
        server_default=text("'[]'"),
    )
    thinking_enabled: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        server_default=text("false"),
    )
    thinking: Mapped[list[Any]] = mapped_column(
        JSON_TYPE,
        nullable=True,
        default=list,
        server_default=text("'[]'"),
    )

    # --- Audit columns ------------------------------------------------------
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )

    # --- Relationships ------------------------------------------------------
    run: Mapped[Run] = relationship("Run", back_populates="agents")

    def __repr__(self) -> str:  # noqa: D105
        return f"<AgentState run_id={self.run_id!r} name={self.name!r} status={self.status!r}>"
