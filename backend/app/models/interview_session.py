"""Interview session model."""

from datetime import datetime, timezone
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, Float, ForeignKey, Integer, JSON, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.models.question import Question
    from app.models.resume import Resume


class InterviewSession(Base):
    """A user's interview setup and its generated questions."""

    __tablename__ = "interview_sessions"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    resume_id: Mapped[int | None] = mapped_column(
        ForeignKey("resumes.id", ondelete="SET NULL"),
        nullable=True,
    )
    resume_question_ratio: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
        server_default="0",
    )
    mode: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="role",
        server_default="role",
    )
    role: Mapped[str] = mapped_column(String(160), nullable=False)
    level: Mapped[str] = mapped_column(String(20), nullable=False)
    topics: Mapped[list[str]] = mapped_column(JSON, nullable=False)
    total_questions: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="created")
    overall_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    report_data: Mapped[dict[str, object] | None] = mapped_column(JSON, nullable=True)
    started_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    ended_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        server_default=func.now(),
        nullable=False,
    )

    resume: Mapped["Resume | None"] = relationship(lazy="joined")
    questions: Mapped[list["Question"]] = relationship(
        back_populates="session",
        cascade="all, delete-orphan",
        order_by="(Question.order_index, Question.is_followup.desc())",
    )

    @property
    def resume_summary(self) -> dict[str, object] | None:
        """Return only the small, display-safe summary for resume-only sessions."""
        if self.mode != "resume" or self.resume is None:
            return None

        profile = self.resume.parsed_profile
        if not isinstance(profile, dict):
            return None

        candidate_name = profile.get("name")
        skills = profile.get("skills")
        projects = profile.get("projects")
        return {
            "resume_id": self.resume.id,
            "original_filename": self.resume.original_filename,
            "candidate_name": (
                candidate_name.strip()
                if isinstance(candidate_name, str) and candidate_name.strip()
                else "Candidate"
            ),
            "top_skills": [
                skill.strip()
                for skill in skills
                if isinstance(skill, str) and skill.strip()
            ][:5]
            if isinstance(skills, list)
            else [],
            "top_projects": [
                project["name"].strip()
                for project in projects
                if isinstance(project, dict)
                and isinstance(project.get("name"), str)
                and project["name"].strip()
            ][:5]
            if isinstance(projects, list)
            else [],
        }
