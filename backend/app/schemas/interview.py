"""Pydantic schemas for interview sessions."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.common import UTCDateTime

InterviewLevel = Literal["beginner", "intermediate", "advanced"]
InterviewMode = Literal["role", "resume"]
InterviewStatus = Literal["created", "in_progress", "completed", "abandoned"]


class InterviewCreateRequest(BaseModel):
    """Validated options for creating an interview session."""

    role: str = Field(min_length=1, max_length=80)
    level: InterviewLevel
    mode: InterviewMode = "role"
    topics: list[str] = Field(default_factory=list, max_length=20)
    total_questions: int = Field(ge=1, le=20)
    resume_id: int | None = Field(default=None, gt=0)
    resume_question_ratio: int = Field(default=0, ge=0, le=100)


class QuestionProgressOut(BaseModel):
    """Completed, answered, and skipped counts for a session's primary questions."""

    answered_count: int
    skipped_count: int
    completed_count: int
    total: int


class ResumeSummaryOut(BaseModel):
    """Small, safe resume context for resume-only sessions."""

    resume_id: int
    original_filename: str
    candidate_name: str
    top_skills: list[str] = Field(max_length=5)
    top_projects: list[str] = Field(max_length=5)


class InterviewSessionOut(BaseModel):
    """Public session fields, excluding private evaluation data."""

    id: int
    role: str
    level: InterviewLevel
    topics: list[str]
    total_questions: int
    mode: InterviewMode
    resume_id: int | None
    resume_question_ratio: int
    resume_summary: ResumeSummaryOut | None = None
    status: InterviewStatus
    overall_score: float | None
    started_at: UTCDateTime | None
    ended_at: UTCDateTime | None
    created_at: UTCDateTime

    model_config = ConfigDict(from_attributes=True)
