"""Speech-to-text through the configured Whisper provider."""

import asyncio
import math
import wave
from array import array
from pathlib import Path
from threading import Lock
from typing import Any

from fastapi import UploadFile
from openai import APIError, OpenAI

from app.core.config import get_settings
from app.core.exceptions import NoSpeechDetectedError, TranscriptionError
from app.utils.audio_utils import (
    convert_audio_to_wav,
    validate_audio_upload,
)
from app.utils.file_utils import create_user_audio_path, relative_audio_path


def _is_silent(wav_path: Path) -> bool:
    """Treat recordings with negligible PCM energy as silence."""
    try:
        with wave.open(str(wav_path), "rb") as wav_file:
            if wav_file.getsampwidth() != 2 or wav_file.getnchannels() != 1:
                raise TranscriptionError("Audio conversion did not produce mono 16-bit WAV.")
            samples = array("h")
            samples.frombytes(wav_file.readframes(wav_file.getnframes()))
    except (OSError, wave.Error) as exc:
        raise TranscriptionError("Could not read the converted WAV audio.") from exc
    if not samples:
        return True
    rms = math.sqrt(sum(sample * sample for sample in samples) / len(samples))
    return rms < 100


_LOCAL_MODEL_LOCK = Lock()
_LOCAL_MODELS: dict[tuple[str, str, str], Any] = {}


def _get_local_model(model_size: str, device: str, compute_type: str) -> Any:
    """Load and reuse the faster-whisper model for local transcription."""
    key = (model_size, device, compute_type)
    with _LOCAL_MODEL_LOCK:
        if key not in _LOCAL_MODELS:
            try:
                from faster_whisper import WhisperModel
            except ImportError as exc:
                raise TranscriptionError(
                    "Local transcription requires faster-whisper. "
                    "Install the backend requirements."
                ) from exc
            _LOCAL_MODELS.clear()
            _LOCAL_MODELS[key] = WhisperModel(
                model_size,
                device=device,
                compute_type=compute_type,
            )
        return _LOCAL_MODELS[key]


def warm_local_model() -> None:
    """Load the configured local model so its first user request is faster."""
    settings = get_settings()
    _get_local_model(
        settings.WHISPER_MODEL,
        settings.WHISPER_DEVICE,
        settings.WHISPER_COMPUTE_TYPE,
    )


def _build_initial_prompt(hint_terms: list[str] | None) -> str | None:
    """Build a bounded Whisper prompt from the current question's vocabulary."""
    if not hint_terms:
        return None
    terms: list[str] = []
    seen: set[str] = set()
    for term in hint_terms:
        normalized = term.strip()
        key = normalized.casefold()
        if normalized and key not in seen:
            candidate = ", ".join([*terms, normalized])
            if len(candidate) > 240:
                break
            terms.append(normalized)
            seen.add(key)
    return ", ".join(terms) or None


def _transcribe_with_api(
    wav_path: Path,
    initial_prompt: str | None,
) -> dict[str, Any]:
    """Transcribe a WAV file through OpenAI's Whisper API."""
    api_key = get_settings().OPENAI_API_KEY
    if not api_key:
        raise TranscriptionError(
            "Whisper API transcription needs an OpenAI API key. "
            "Switch WHISPER_PROVIDER=local to transcribe on this machine instead."
        )
    try:
        with wav_path.open("rb") as audio_file:
            request_options: dict[str, Any] = {}
            if initial_prompt:
                request_options["prompt"] = initial_prompt
            result = OpenAI(api_key=api_key).audio.transcriptions.create(
                model="whisper-1",
                file=audio_file,
                response_format="verbose_json",
                **request_options,
            )
    except APIError as exc:
        raise TranscriptionError("Whisper transcription failed. Please try again.") from exc
    return {
        "text": result.text,
        "language": getattr(result, "language", None),
        "duration": getattr(result, "duration", None),
    }


def _transcribe_with_local_model(
    wav_path: Path,
    model_size: str,
    initial_prompt: str | None,
) -> dict[str, Any]:
    """Transcribe a WAV file with a cached faster-whisper model."""
    try:
        settings = get_settings()
        model = _get_local_model(
            model_size,
            settings.WHISPER_DEVICE,
            settings.WHISPER_COMPUTE_TYPE,
        )
        options: dict[str, str] = {}
        if initial_prompt:
            options["initial_prompt"] = initial_prompt
        segments, info = model.transcribe(str(wav_path), **options)
        text = " ".join(segment.text.strip() for segment in segments).strip()
    except TranscriptionError:
        raise
    except (OSError, RuntimeError) as exc:
        raise TranscriptionError("Local Whisper transcription failed. Please try again.") from exc
    return {
        "text": text,
        "language": info.language,
        "duration": info.duration,
    }


def transcribe(
    wav_path: str | Path,
    hint_terms: list[str] | None = None,
) -> dict[str, Any]:
    """Return validated transcript text, detected language, and audio duration."""
    path = Path(wav_path)
    if _is_silent(path):
        raise NoSpeechDetectedError(
            "We could not hear anything, please try again."
        )

    settings = get_settings()
    initial_prompt = _build_initial_prompt(hint_terms)
    provider = settings.WHISPER_PROVIDER
    if provider == "api":
        result = _transcribe_with_api(path, initial_prompt)
    else:
        result = _transcribe_with_local_model(
            path,
            settings.WHISPER_MODEL,
            initial_prompt,
        )

    text = str(result.get("text") or "").strip()
    if not text:
        raise NoSpeechDetectedError(
            "We could not hear anything, please try again."
        )
    duration = result.get("duration")
    if duration is None:
        with wave.open(str(path), "rb") as wav_file:
            duration = wav_file.getnframes() / wav_file.getframerate()
    return {
        "text": text,
        "language": result.get("language"),
        "duration": float(duration),
    }


async def transcribe_upload(
    upload: UploadFile,
    user_id: int,
    hint_terms: list[str] | None = None,
) -> dict[str, Any]:
    """Persist, convert, and transcribe one validated user audio upload."""
    extension = validate_audio_upload(upload.filename or "", upload.content_type or "", 1)
    source_path = create_user_audio_path(user_id, extension)
    wav_path = create_user_audio_path(user_id, "wav")
    size_bytes = 0

    succeeded = False
    try:
        with source_path.open("wb") as audio_file:
            while chunk := await upload.read(1024 * 1024):
                size_bytes += len(chunk)
                validate_audio_upload(upload.filename or "", upload.content_type or "", size_bytes)
                audio_file.write(chunk)
        validate_audio_upload(upload.filename or "", upload.content_type or "", size_bytes)

        duration = await asyncio.to_thread(convert_audio_to_wav, source_path, wav_path)
        transcript = await asyncio.to_thread(transcribe, wav_path, hint_terms)
        transcript["duration"] = duration
        transcript["audio_path"] = (
            relative_audio_path(source_path)
            if get_settings().KEEP_AUDIO
            else None
        )
        succeeded = True
        return transcript
    finally:
        wav_path.unlink(missing_ok=True)
        if not succeeded or not get_settings().KEEP_AUDIO:
            source_path.unlink(missing_ok=True)
