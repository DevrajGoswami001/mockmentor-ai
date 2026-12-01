"""Interview question model."""

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.models.interview_session import InterviewSession


class Question(Base):
    """A generated interview question and its private evaluation key points."""

    __tablename__ = "questions"

    id: Mapped[int] = mapped_column(primary_key=True)
    session_id: Mapped[int] = mapped_column(
        ForeignKey("interview_sessions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    text: Mapped[str] = mapped_column(Text, nullable=False)
    topic: Mapped[str] = mapped_column(String(160), nullable=False)
    difficulty: Mapped[str] = mapped_column(String(20), nullable=False)
    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="pending",
        server_default="pending",
    )
    source: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="role",
        server_default="role",
    )
    order_index: Mapped[int] = mapped_column(Integer, nullable=False)
    is_followup: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    parent_question_id: Mapped[int | None] = mapped_column(
        ForeignKey("questions.id", ondelete="SET NULL"),
        nullable=True,
    )
    expected_key_points: Mapped[list[str]] = mapped_column(JSON, nullable=False)
    presented_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    session: Mapped["InterviewSession"] = relationship(back_populates="questions")
    parent_question: Mapped["Question | None"] = relationship(
        remote_side="Question.id",
        back_populates="followups",
    )
    followups: Mapped[list["Question"]] = relationship(
        back_populates="parent_question",
    )
