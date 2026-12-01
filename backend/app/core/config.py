"""Pydantic Settings loaded from environment / .env (S1)."""

from functools import lru_cache
from typing import Literal

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application configuration. Secrets come from env, never from source."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "MockMentor AI"
    ENV: Literal["dev", "prod"] = "dev"
    DATABASE_URL: str = "postgresql://user:password@localhost:5432/mockmentor"
    SECRET_KEY: str = "development-only-change-me"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-3.6-flash"
    GEMINI_MODEL_EVAL: str | None = None
    GEMINI_REQUEST_TIMEOUT_SECONDS: int = Field(default=120, ge=1)
    GEMINI_MAX_RETRIES: int = 3
    GEMINI_RETRY_BACKOFF_SECONDS: float = 0.5
    MAX_FOLLOWUPS_PER_QUESTION: int = Field(default=1, ge=1, le=2)
    MAX_FOLLOWUPS_PER_SESSION: int = Field(default=2, ge=0)
    WHISPER_PROVIDER: Literal["api", "local"] = "local"
    WHISPER_MODEL: Literal[
        "tiny", "base", "small", "medium", "large", "large-v2", "large-v3", "turbo"
    ] = "base"
    WHISPER_DEVICE: str = "cpu"
    WHISPER_COMPUTE_TYPE: str = "int8"
    OPENAI_API_KEY: str = ""
    # JSON list in .env, e.g. ["http://localhost:5173", "http://localhost:5174"]
    CORS_ORIGINS: list[str] = [
        "http://localhost:5173",
        "http://localhost:5174",
        "http://127.0.0.1:5173",
        "http://127.0.0.1:5174",
    ]
    AUDIO_DIR: str = "data/audio"
    KEEP_AUDIO: bool = False
    RESUME_DIR: str = "data/resumes"
    MAX_AUDIO_SIZE_MB: int = Field(default=25, ge=1)
    MAX_AUDIO_DURATION_SECONDS: int = Field(default=300, ge=1)
    MAX_UPLOAD_REQUEST_OVERHEAD_MB: int = Field(default=1, ge=0)
    FFMPEG_TIMEOUT_SECONDS: int = Field(default=60, ge=1)
    FFMPEG_PATH: str = "ffmpeg"
    AUTH_RATE_LIMIT: str = "5/minute"
    TRANSCRIBE_RATE_LIMIT: str = "10/minute"
    ANSWER_RATE_LIMIT: str = "20/minute"
    APP_VERSION: str = "0.1.0"

    @model_validator(mode="after")
    def require_production_secret(self) -> "Settings":
        """Reject the development signing key and short keys in production."""
        if self.ENV == "prod" and len(self.SECRET_KEY) < 32:
            raise ValueError("SECRET_KEY must be at least 32 characters in production")
        return self


@lru_cache
def get_settings() -> Settings:
    """Return a process-wide Settings instance (cached)."""
    return Settings()
