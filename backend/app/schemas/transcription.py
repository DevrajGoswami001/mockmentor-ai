"""Response schema for uploaded audio transcription."""

from pydantic import BaseModel


class TranscriptionOut(BaseModel):
    """Transcript metadata returned before the user submits an answer."""

    transcript: str
    language: str | None
    duration: float
    audio_path: str | None
