"""Incremental per-user topic performance statistics."""

from datetime import datetime, timezone

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class TopicStat(Base):
    """Running average performance for one topic and role owned by a user."""

    __tablename__ = "topic_stats"
    __table_args__ = (
        CheckConstraint(
            "source IN ('role', 'resume')",
            name="ck_topic_stats_source",
        ),
        UniqueConstraint(
            "user_id",
            "role",
            "topic",
            "source",
            name="uq_topic_stats_user_role_topic_source",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    topic: Mapped[str] = mapped_column(String(160), nullable=False)
    role: Mapped[str] = mapped_column(String(160), nullable=False)
    source: Mapped[str] = mapped_column(
        String(10),
        nullable=False,
        default="role",
        server_default="role",
    )
    attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    average_score: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    last_score: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        server_default=func.now(),
        nullable=False,
    )
