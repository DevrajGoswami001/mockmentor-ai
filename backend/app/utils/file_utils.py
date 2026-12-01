"""Safe audio paths scoped to an authenticated user."""

from pathlib import Path
from uuid import uuid4

from app.core.config import get_settings


class UserFilePathError(ValueError):
    """Raised when a user-scoped storage path is invalid."""


def create_user_directory(user_id: int, root_dir: str | Path) -> Path:
    """Create and return one user's directory under a configured storage root."""
    root = Path(root_dir).expanduser().resolve()
    user_directory = (root / str(user_id)).resolve()
    if not user_directory.is_relative_to(root):
        raise UserFilePathError("Invalid user file directory")
    user_directory.mkdir(parents=True, exist_ok=True)
    return user_directory


def create_user_file_path(
    user_id: int,
    root_dir: str | Path,
    extension: str,
) -> Path:
    """Return a random file path inside one user's storage directory."""
    normalized_extension = extension.lower()
    if (
        not normalized_extension.startswith(".")
        or Path(normalized_extension).name != normalized_extension
    ):
        raise UserFilePathError("Invalid file extension")
    return create_user_directory(user_id, root_dir) / f"{uuid4().hex}{normalized_extension}"


def relative_user_file_path(path: Path, root_dir: str | Path) -> str:
    """Return a stored file path relative to its configured storage root."""
    root = Path(root_dir).expanduser().resolve()
    resolved_path = path.resolve()
    if not resolved_path.is_relative_to(root):
        raise UserFilePathError("File is outside the configured storage directory")
    return resolved_path.relative_to(root).as_posix()


def resolve_user_file_path(
    user_id: int,
    stored_path: str,
    root_dir: str | Path,
    allowed_extensions: set[str],
    *,
    must_exist: bool = True,
) -> Path:
    """Resolve a saved file and reject paths outside the requesting user's folder."""
    root = Path(root_dir).expanduser().resolve()
    user_directory = (root / str(user_id)).resolve()
    candidate = (root / stored_path).resolve()
    normalized_extensions = {extension.lower() for extension in allowed_extensions}
    if (
        not candidate.is_relative_to(user_directory)
        or candidate.parent != user_directory
        or candidate.suffix.lower() not in normalized_extensions
        or (must_exist and not candidate.is_file())
    ):
        raise UserFilePathError("File was not found for this user")
    return candidate


class AudioPathError(ValueError):
    """Raised when an audio path is outside the requesting user's directory."""


def create_user_audio_path(user_id: int, extension: str) -> Path:
    """Create a UUID-based audio path inside the user's configured directory."""
    normalized_extension = extension.lower().lstrip(".")
    if normalized_extension not in {"webm", "wav", "mp3", "m4a", "ogg"}:
        raise AudioPathError("Unsupported audio file type")

    try:
        return create_user_file_path(
            user_id,
            get_settings().AUDIO_DIR,
            f".{normalized_extension}",
        )
    except UserFilePathError as exc:
        raise AudioPathError("Invalid user audio directory") from exc


def resolve_user_audio_path(user_id: int, stored_path: str) -> Path:
    """Resolve a saved relative audio path and reject paths outside the user folder."""
    try:
        return resolve_user_file_path(
            user_id,
            stored_path,
            get_settings().AUDIO_DIR,
            {".webm", ".wav", ".mp3", ".m4a", ".ogg"},
        )
    except UserFilePathError as exc:
        raise AudioPathError("Audio file was not found for this user") from exc


def relative_audio_path(path: Path) -> str:
    """Return a path relative to AUDIO_DIR for storage and API responses."""
    try:
        return relative_user_file_path(path, get_settings().AUDIO_DIR)
    except UserFilePathError as exc:
        raise AudioPathError(
            "Audio file is outside the configured audio directory"
        ) from exc
