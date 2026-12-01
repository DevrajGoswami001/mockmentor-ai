"""Pydantic schemas for submitted interview answers."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.schemas.common import UTCDateTime
from app.schemas.evaluation import EvaluationOut
from app.schemas.interview import QuestionProgressOut
from app.schemas.question import QuestionOut


class AnswerCreate(BaseModel):
    """Validated text or voice answer submitted for an interview question."""

    text: str = Field(min_length=1)
    time_taken_seconds: int = Field(ge=0)
    input_type: Literal["text", "voice"] = "text"
    audio_path: str | None = None

    @field_validator("text")
    @classmethod
    def require_nonempty_text(cls, value: str) -> str:
        """Trim answers and reject submissions containing only whitespace."""
        value = value.strip()
        if not value:
            raise ValueError("Answer text must not be empty")
        return value

    @field_validator("audio_path")
    @classmethod
    def normalize_empty_audio_path(cls, value: str | None) -> str | None:
        """Store an omitted or blank optional audio path consistently."""
        if value is None:
            return None
        return value.strip() or None

    @model_validator(mode="after")
    def validate_audio_path(self) -> "AnswerCreate":
        """Validate any retained audio path and reject paths for text answers."""
        if self.input_type == "text" and self.audio_path is not None:
            raise ValueError("Text answers must not include an audio path")
        return self


class AnswerOut(BaseModel):
    """Saved answer fields returned to the authenticated user."""

    id: int
    question_id: int
    session_id: int
    user_id: int
    text: str
    audio_path: str | None
    transcript: str | None
    input_type: Literal["text", "voice"]
    time_taken_seconds: int
    created_at: UTCDateTime

    model_config = ConfigDict(from_attributes=True)


class AnswerSubmissionOut(BaseModel):
    """Saved answer, its evaluation, and the interview's answer progress."""

    answer: AnswerOut
    evaluation: EvaluationOut | None = None
    evaluation_error_code: Literal["evaluation_failed"] | None = None
    followup_error_code: Literal["followup_failed"] | None = None
    followup_question: QuestionOut | None = None
    progress: QuestionProgressOut
    is_last_question: bool
