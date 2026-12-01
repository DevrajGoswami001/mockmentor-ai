"""Application exceptions and safe HTTP error responses."""


class ApplicationError(Exception):
    """Base for expected application errors safe to return to API clients."""

    code = "APPLICATION_ERROR"
    status_code = 400

    def __init__(self, message: str) -> None:
        """Create an application error with a client-safe message."""
        super().__init__(message)
        self.message = message


class NotFoundError(ApplicationError):
    """Raised when a requested resource is unavailable to the current user."""

    code = "NOT_FOUND"
    status_code = 404


class ConflictError(ApplicationError):
    """Raised when a requested operation conflicts with current state."""

    code = "CONFLICT"
    status_code = 409


class LLMOutputError(ValueError):
    """Raised when an LLM response is malformed or fails schema validation."""


class TranscriptionError(RuntimeError):
    """Raised when speech-to-text cannot produce a usable answer."""


class NoSpeechDetectedError(TranscriptionError):
    """Raised when an audio recording contains no usable speech."""
