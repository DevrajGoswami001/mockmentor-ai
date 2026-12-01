"""Validated API response schemas for performance analytics."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, field_validator

from app.schemas.common import UTCDateTime


class TopicStatOut(BaseModel):
    """A user's stored running average for a role and topic."""

    topic: str
    role: str
    source: Literal["role", "resume"]
    attempts: int
    average_score: float
    last_score: float
    updated_at: UTCDateTime

    model_config = ConfigDict(from_attributes=True)

    @field_validator("average_score", "last_score")
    @classmethod
    def format_scores_to_one_decimal(cls, value: float) -> float:
        return round(value, 1)


class AnalyticsOverview(BaseModel):
    """Summary metrics for the authenticated user's interview history."""

    total_sessions: int
    completed_sessions: int
    answers_evaluated: int
    skipped_count: int
    average_score: float
    best_topic: TopicStatOut | None
    weakest_topic: TopicStatOut | None


class ScoreTrendPoint(BaseModel):
    """One scored session in the user's performance trend."""

    session_id: int
    role: str
    date: UTCDateTime
    score: float


class SkillBreakdown(BaseModel):
    """Average rubric dimension scores on the evaluation's 0-10 scale."""

    correctness: float
    relevance: float
    depth: float
    clarity: float
