"""Validated LLM outputs and API response schema for interview evaluations."""

import re
from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.schemas.common import UTCDateTime


class EvaluationOutput(BaseModel):
    """Strict rubric evaluation returned by the LLM."""

    model_config = ConfigDict(extra="forbid", strict=True)

    correctness: int
    relevance: int
    depth: int
    clarity: int
    confidence: Literal["high", "medium", "low"]
    strengths: list[str] = Field(max_length=10)
    weaknesses: list[str] = Field(max_length=10)
    missing_points: list[str] = Field(max_length=10)
    feedback: str
    improved_answer_example: str

    @field_validator("correctness", "relevance", "depth", "clarity")
    @classmethod
    def score_must_be_in_range(cls, value: int) -> int:
        """Require rubric scores to use the inclusive 0-10 range."""
        if not 0 <= value <= 10:
            raise ValueError("Scores must be between 0 and 10")
        return value

    @field_validator("feedback", "improved_answer_example")
    @classmethod
    def require_nonempty_text(cls, value: str) -> str:
        """Reject blank feedback and improved-answer examples."""
        value = value.strip()
        if not value:
            raise ValueError("This field must not be empty")
        return value

    @field_validator("improved_answer_example")
    @classmethod
    def require_four_to_six_sentences(cls, value: str) -> str:
        sentences = [
            sentence
            for sentence in re.split(r"(?<=[.!?])\s+", value)
            if sentence.strip()
        ]
        if not 4 <= len(sentences) <= 6:
            raise ValueError("The model answer must contain 4 to 6 sentences")
        return value

    @field_validator("strengths", "weaknesses", "missing_points")
    @classmethod
    def require_nonempty_list_items(cls, value: list[str]) -> list[str]:
        """Ensure evidence lists contain only meaningful strings."""
        normalized = [item.strip() for item in value]
        if any(not item for item in normalized):
            raise ValueError("List items must not be empty")
        return normalized


class FollowUpDecision(BaseModel):
    """Strict decision and optional question returned by the LLM."""

    model_config = ConfigDict(extra="forbid", strict=True)

    should_followup: bool
    reason: str
    followup_question: str | None
    target_topic: str

    @field_validator("reason", "target_topic")
    @classmethod
    def require_nonempty_text(cls, value: str) -> str:
        """Require a reason and a topic for every decision."""
        value = value.strip()
        if not value:
            raise ValueError("This field must not be empty")
        return value

    @field_validator("followup_question")
    @classmethod
    def normalize_followup_question(cls, value: str | None) -> str | None:
        """Reject blank questions while preserving null for a negative decision."""
        if value is None:
            return None
        value = value.strip()
        if not value:
            raise ValueError("Follow-up question must not be empty")
        return value

    @model_validator(mode="after")
    def followup_question_matches_decision(self) -> Self:
        """Require a question only when follow-up was recommended."""
        if self.should_followup != (self.followup_question is not None):
            raise ValueError(
                "followup_question must be present exactly when should_followup is true"
            )
        return self


class EvaluationOut(BaseModel):
    """Persisted evaluation returned to the authenticated user."""

    id: int
    answer_id: int
    correctness: float = Field(ge=0, le=10)
    relevance: float = Field(ge=0, le=10)
    depth: float = Field(ge=0, le=10)
    clarity: float = Field(ge=0, le=10)
    overall_score: float = Field(ge=0, le=10)
    confidence: Literal["high", "medium", "low"]
    strengths: list[str]
    weaknesses: list[str]
    missing_points: list[str]
    feedback: str
    improved_answer_example: str
    followup_recommended: bool
    prompt_version: str
    created_at: UTCDateTime

    model_config = ConfigDict(from_attributes=True)
