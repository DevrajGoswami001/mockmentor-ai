"""Persisted rubric scores and feedback for an interview answer."""

from datetime import datetime, timezone
from typing import TYPE_CHECKING

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    JSON,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.models.answer import Answer


class Evaluation(Base):
    """One validated, user-visible evaluation for a submitted answer."""

    __tablename__ = "evaluations"
    __table_args__ = (
        UniqueConstraint("answer_id", name="uq_evaluations_answer_id"),
        CheckConstraint(
            "correctness BETWEEN 0 AND 10 AND relevance BETWEEN 0 AND 10 "
            "AND depth BETWEEN 0 AND 10 AND clarity BETWEEN 0 AND 10 "
            "AND overall_score BETWEEN 0 AND 10",
            name="ck_evaluations_scores_0_to_10",
        ),
        CheckConstraint(
            "confidence IN ('high', 'medium', 'low')",
            name="ck_evaluations_confidence",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    answer_id: Mapped[int] = mapped_column(
        ForeignKey("answers.id", ondelete="CASCADE"),
        nullable=False,
    )
    correctness: Mapped[float] = mapped_column(Float, nullable=False)
    relevance: Mapped[float] = mapped_column(Float, nullable=False)
    depth: Mapped[float] = mapped_column(Float, nullable=False)
    clarity: Mapped[float] = mapped_column(Float, nullable=False)
    overall_score: Mapped[float] = mapped_column(Float, nullable=False)
    confidence: Mapped[str] = mapped_column(
        String(10),
        nullable=False,
        default="medium",
        server_default="medium",
    )
    strengths: Mapped[list[str]] = mapped_column(JSON, nullable=False)
    weaknesses: Mapped[list[str]] = mapped_column(JSON, nullable=False)
    missing_points: Mapped[list[str]] = mapped_column(JSON, nullable=False)
    feedback: Mapped[str] = mapped_column(Text, nullable=False)
    improved_answer_example: Mapped[str] = mapped_column(Text, nullable=False)
    followup_recommended: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        server_default="false",
    )
    prompt_version: Mapped[str] = mapped_column(String(32), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        server_default=func.now(),
        nullable=False,
    )

    answer: Mapped["Answer"] = relationship(back_populates="evaluation")
