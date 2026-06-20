"""SQLAlchemy model for pipeline Run execution."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Float,
    String,
    Text,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.database.base import JSON_TYPE, Base

if TYPE_CHECKING:
    from src.database.agent_state import AgentState

RUN_STATUSES = ("queued", "running", "completed", "failed", "cancelled")


class Run(Base):
    """A single pipeline execution tracking its topic, timing, and outcome."""

    __tablename__ = "runs"
    __table_args__ = (
        CheckConstraint(
            f"status IN ({', '.join(repr(s) for s in RUN_STATUSES)})",
            name="valid_status",
        ),
        CheckConstraint(
            "total_duration_ms IS NULL OR total_duration_ms >= 0",
            name="duration_non_negative",
        ),
    )

    # --- Identity -----------------------------------------------------------
    run_id: Mapped[str] = mapped_column(String(12), primary_key=True)

    # --- Core fields --------------------------------------------------------
    topic: Mapped[str] = mapped_column(Text, nullable=False)
    model_name: Mapped[str] = mapped_column(String(255), nullable=False)
    status: Mapped[str] = mapped_column(String(50), nullable=False)
    pipeline_stages: Mapped[list[str]] = mapped_column(
        JSON_TYPE,
        nullable=False,
        server_default=text("'[]'"),
    )
    start_time: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )

    # --- Run options --------------------------------------------------------
    force: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        server_default=text("false"),
        default=False,
    )

    # --- Outcome ------------------------------------------------------------
    total_duration_ms: Mapped[float | None] = mapped_column(
        Float,
        nullable=True,
    )
    output_path: Mapped[str | None] = mapped_column(Text, nullable=True)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)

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
    agents: Mapped[list[AgentState]] = relationship(
        "AgentState",
        back_populates="run",
        cascade="all, delete-orphan",
        lazy="selectin",
    )

    def __repr__(self) -> str:  # noqa: D105
        return f"<Run run_id={self.run_id!r} topic={self.topic!r} status={self.status!r}>"
