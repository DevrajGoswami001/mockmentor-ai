"""Runtime configuration validation tests."""

import pytest
from pydantic import ValidationError

from app.core.config import Settings


def test_production_requires_a_long_jwt_signing_secret() -> None:
    """Production configuration rejects short signing keys."""
    with pytest.raises(ValidationError, match="at least 32 characters"):
        Settings(ENV="prod", SECRET_KEY="short-key")

    settings = Settings(ENV="prod", SECRET_KEY="production-key-with-at-least-32-chars")
    assert settings.SECRET_KEY == "production-key-with-at-least-32-chars"


def test_local_whisper_defaults_need_no_api_key() -> None:
    settings = Settings(
        WHISPER_PROVIDER="local",
        OPENAI_API_KEY="",
        _env_file=None,
    )

    assert settings.WHISPER_MODEL == "base"
    assert settings.WHISPER_DEVICE == "cpu"
    assert settings.WHISPER_COMPUTE_TYPE == "int8"
