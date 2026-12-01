"""Pydantic schemas for generated and client-visible questions."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field
from pydantic import field_validator


class GeneratedQuestion(BaseModel):
    """Validated LLM question including private evaluation key points."""

    text: str = Field(min_length=10, max_length=1000)
    topic: str = Field(min_length=1, max_length=160)
    difficulty: Literal["easy", "medium", "hard"]
    expected_key_points: list[str] = Field(min_length=1, max_length=20)
    source: Literal["role", "resume"] = "role"

    @field_validator("text", "topic")
    @classmethod
    def text_fields_must_not_be_blank(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("Text must not be empty")
        return normalized

    @field_validator("expected_key_points")
    @classmethod
    def key_points_must_not_be_blank(cls, values: list[str]) -> list[str]:
        normalized = [value.strip() for value in values]
        if any(not value for value in normalized):
            raise ValueError("Expected key points must not be empty")
        return normalized


QuestionStatus = Literal["pending", "answered", "skipped"]


class QuestionGenerationOutput(BaseModel):
    """Validated question-generation response from the LLM."""

    questions: list[GeneratedQuestion] = Field(max_length=25)


class QuestionOut(BaseModel):
    """Question fields safe to return during an interview."""

    id: int
    session_id: int
    text: str
    topic: str
    difficulty: str
    order_index: int
    is_followup: bool
    parent_question_id: int | None
    status: QuestionStatus
    source: Literal["role", "resume"]

    model_config = ConfigDict(from_attributes=True)
