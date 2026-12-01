"""Validate audio uploads and convert them to the Whisper input format."""

import math
import shutil
import subprocess
from pathlib import Path

from app.core.config import get_settings

ALLOWED_AUDIO_TYPES: dict[str, set[str]] = {
    ".webm": {"audio/webm", "video/webm"},
    ".wav": {"audio/wav", "audio/x-wav", "audio/wave"},
    ".mp3": {"audio/mpeg", "audio/mp3"},
    ".m4a": {"audio/mp4", "audio/x-m4a", "audio/m4a"},
    ".ogg": {"audio/ogg", "audio/opus"},
}


class AudioUploadError(ValueError):
    """Raised when an uploaded audio file violates the accepted limits."""


class AudioConversionError(RuntimeError):
    """Raised when ffmpeg cannot convert an uploaded audio file."""


class AudioToolsUnavailableError(AudioConversionError):
    """Raised when the ffmpeg tools required for conversion are missing."""


def _missing_ffmpeg_message(tool_name: str) -> str:
    """Explain how to install ffmpeg and configure a non-PATH installation."""
    return (
        f"{tool_name} is required for audio conversion. Install it with "
        "`winget install ffmpeg`, then restart the backend. If it is not on PATH, "
        "set FFMPEG_PATH to the full path of ffmpeg.exe (for example, "
        "`C:\\ffmpeg\\bin\\ffmpeg.exe`)."
    )


def _resolve_audio_tool(tool_name: str) -> str | None:
    """Resolve ffmpeg tools from FFMPEG_PATH or the system PATH."""
    configured_path = getattr(get_settings(), "FFMPEG_PATH", "ffmpeg").strip()
    configured = Path(configured_path).expanduser()
    has_explicit_path = (
        configured.is_absolute()
        or "\\" in configured_path
        or "/" in configured_path
    )

    if not has_explicit_path:
        return shutil.which(tool_name)

    executable_name = tool_name + (configured.suffix if configured.suffix else "")
    candidate = (
        configured / executable_name
        if configured.is_dir()
        else configured
        if tool_name == "ffmpeg"
        else configured.with_name(executable_name)
    )
    if candidate.is_file():
        return str(candidate)
    return shutil.which(tool_name)


def validate_audio_upload(filename: str, content_type: str, size_bytes: int) -> str:
    """Validate an audio filename, declared media type, and byte size."""
    extension = Path(filename).suffix.lower()
    allowed_media_types = ALLOWED_AUDIO_TYPES.get(extension)
    if allowed_media_types is None:
        raise AudioUploadError("Unsupported audio file type. Use webm, wav, mp3, m4a, or ogg.")

    media_type = content_type.split(";", maxsplit=1)[0].strip().lower()
    if media_type and media_type not in allowed_media_types:
        raise AudioUploadError("The uploaded file type does not match its audio format.")

    if size_bytes <= 0:
        raise AudioUploadError("The audio file is empty.")
    max_bytes = get_settings().MAX_AUDIO_SIZE_MB * 1024 * 1024
    if size_bytes > max_bytes:
        raise AudioUploadError(
            f"Audio file is too large. Maximum size is {get_settings().MAX_AUDIO_SIZE_MB} MB."
        )
    return extension[1:]


def _get_audio_duration(input_path: Path, timeout: int) -> float:
    """Read media duration with ffprobe before starting the conversion."""
    ffprobe = _resolve_audio_tool("ffprobe")
    if ffprobe is None:
        raise AudioToolsUnavailableError(_missing_ffmpeg_message("ffprobe"))
    try:
        result = subprocess.run(
            [
                ffprobe,
                "-v",
                "error",
                "-show_entries",
                "format=duration",
                "-of",
                "default=noprint_wrappers=1:nokey=1",
                str(input_path),
            ],
            capture_output=True,
            text=True,
            check=False,
            timeout=timeout,
        )
    except subprocess.TimeoutExpired as exc:
        raise AudioConversionError("Checking audio duration timed out.") from exc
    if result.returncode != 0:
        raise AudioConversionError("The uploaded file is not a valid audio recording.")
    try:
        duration = float(result.stdout.strip())
    except ValueError as exc:
        raise AudioConversionError("Could not determine the audio duration.") from exc
    if not math.isfinite(duration) or duration <= 0:
        raise AudioUploadError("The audio recording has no playable duration.")
    max_duration = get_settings().MAX_AUDIO_DURATION_SECONDS
    if duration > max_duration:
        raise AudioUploadError(
            f"Audio recording is too long. Maximum duration is {max_duration} seconds."
        )
    return duration


def convert_audio_to_wav(input_path: Path, output_path: Path) -> float:
    """Convert audio to 16 kHz mono PCM WAV and return its original duration."""
    settings = get_settings()
    ffmpeg = _resolve_audio_tool("ffmpeg")
    if ffmpeg is None:
        raise AudioToolsUnavailableError(_missing_ffmpeg_message("ffmpeg"))

    duration = _get_audio_duration(input_path, settings.FFMPEG_TIMEOUT_SECONDS)
    try:
        result = subprocess.run(
            [
                ffmpeg,
                "-nostdin",
                "-y",
                "-v",
                "error",
                "-i",
                str(input_path),
                "-vn",
                "-ac",
                "1",
                "-ar",
                "16000",
                "-c:a",
                "pcm_s16le",
                str(output_path),
            ],
            capture_output=True,
            text=True,
            check=False,
            timeout=settings.FFMPEG_TIMEOUT_SECONDS,
        )
    except subprocess.TimeoutExpired as exc:
        raise AudioConversionError("Audio conversion timed out. Please try a shorter recording.") from exc
    if result.returncode != 0:
        raise AudioConversionError("Could not convert the uploaded audio. Please try another recording.")
    return duration
