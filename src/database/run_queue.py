"""SQLAlchemy model for persisted server run queue entries."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column

from src.database.base import Base

QUEUE_STATUSES = ("queued", "running", "completed", "failed", "cancelled")


class RunQueue(Base):
    """Persisted queue entry for one pipeline run."""

    __tablename__ = "run_queue"
    __table_args__ = (
        CheckConstraint(
            f"status IN ({', '.join(repr(s) for s in QUEUE_STATUSES)})",
            name="valid_queue_status",
        ),
        CheckConstraint("position >= 0", name="queue_position_non_negative"),
    )

    run_id: Mapped[str] = mapped_column(
        String(12),
        ForeignKey("runs.run_id", ondelete="CASCADE"),
        primary_key=True,
    )
    status: Mapped[str] = mapped_column(String(50), nullable=False)
    position: Mapped[int] = mapped_column(Integer, nullable=False)
    worker_id: Mapped[str | None] = mapped_column(String(100), nullable=True)
    queued_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
