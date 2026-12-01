"""Audio validation and Whisper transcription tests."""

import asyncio
import io
import sys
from types import ModuleType, SimpleNamespace

import pytest
from fastapi import UploadFile
from sqlalchemy import select
from starlette.datastructures import Headers

from app.models.answer import Answer
from app.models.interview_session import InterviewSession
from app.models.question import Question
from app.models.resume import Resume
from app.models.user import User
from app.services import transcription_service
from app.services.transcription_service import TranscriptionError
from app.utils import audio_utils, file_utils
from app.utils.audio_utils import AudioUploadError


def test_transcribe_returns_whisper_result(monkeypatch, tmp_path) -> None:
    """A Whisper transcript is trimmed and returned with provider metadata."""
    wav_path = tmp_path / "answer.wav"
    wav_path.touch()
    monkeypatch.setattr(
        transcription_service,
        "get_settings",
        lambda: SimpleNamespace(WHISPER_PROVIDER="api"),
    )
    monkeypatch.setattr(transcription_service, "_is_silent", lambda path: False)
    monkeypatch.setattr(
        transcription_service,
        "_transcribe_with_api",
        lambda path, prompt: {
            "text": "  A clear answer.  ",
            "language": "en",
            "duration": 3.2,
        },
    )

    result = transcription_service.transcribe(wav_path)

    assert result == {"text": "A clear answer.", "language": "en", "duration": 3.2}


def test_local_whisper_model_is_loaded_once_with_configured_options(
    monkeypatch,
) -> None:
    calls = []

    class FakeWhisperModel:
        def __init__(self, model, *, device, compute_type) -> None:
            calls.append((model, device, compute_type))

    fake_module = ModuleType("faster_whisper")
    fake_module.WhisperModel = FakeWhisperModel
    monkeypatch.setitem(sys.modules, "faster_whisper", fake_module)
    monkeypatch.setattr(transcription_service, "_LOCAL_MODELS", {})
    monkeypatch.setattr(
        transcription_service,
        "get_settings",
        lambda: SimpleNamespace(
            WHISPER_MODEL="base",
            WHISPER_DEVICE="cpu",
            WHISPER_COMPUTE_TYPE="int8",
        ),
    )

    transcription_service.warm_local_model()
    model = transcription_service._get_local_model("base", "cpu", "int8")

    assert model is not None
    assert calls == [("base", "cpu", "int8")]


def test_transcribe_rejects_empty_whisper_transcript(monkeypatch, tmp_path) -> None:
    """An empty Whisper result cannot be submitted as an answer."""
    wav_path = tmp_path / "answer.wav"
    wav_path.touch()
    monkeypatch.setattr(
        transcription_service,
        "get_settings",
        lambda: SimpleNamespace(WHISPER_PROVIDER="api"),
    )
    monkeypatch.setattr(transcription_service, "_is_silent", lambda path: False)
    monkeypatch.setattr(
        transcription_service,
        "_transcribe_with_api",
        lambda path, prompt: {"text": "  ", "language": "en", "duration": 3.2},
    )

    with pytest.raises(
        TranscriptionError,
        match="We could not hear anything, please try again",
    ):
        transcription_service.transcribe(wav_path)


def test_transcribe_upload_saves_audio_under_user_directory(monkeypatch, tmp_path) -> None:
    """Successful uploads use a generated filename inside the user's directory."""
    monkeypatch.setattr(
        transcription_service,
        "get_settings",
        lambda: SimpleNamespace(
            AUDIO_DIR=str(tmp_path),
            MAX_AUDIO_SIZE_MB=1,
            KEEP_AUDIO=True,
        ),
    )
    monkeypatch.setattr(
        audio_utils,
        "get_settings",
        lambda: SimpleNamespace(MAX_AUDIO_SIZE_MB=1),
    )
    monkeypatch.setattr(
        file_utils,
        "get_settings",
        lambda: SimpleNamespace(AUDIO_DIR=str(tmp_path)),
    )
    conversion_paths = []

    def mock_convert(input_path, output_path):
        conversion_paths.append((input_path, output_path))
        return 2.5

    monkeypatch.setattr(transcription_service, "convert_audio_to_wav", mock_convert)
    monkeypatch.setattr(
        transcription_service,
        "transcribe",
        lambda wav_path, hint_terms: {
            "text": "A clear answer.",
            "language": "en",
            "duration": 2.5,
        },
    )
    upload = UploadFile(
        file=io.BytesIO(b"audio bytes"),
        filename="../../untrusted.wav",
        headers=Headers({"content-type": "audio/wav"}),
    )

    result = asyncio.run(transcription_service.transcribe_upload(upload, user_id=42))

    assert result["text"] == "A clear answer."
    assert result["audio_path"].startswith("42/")
    assert (tmp_path / result["audio_path"]).is_file()
    assert conversion_paths[0][0] != conversion_paths[0][1]
    assert "untrusted" not in result["audio_path"]


def _create_interview_question(test_db, user_id: int) -> tuple[int, int]:
    interview = InterviewSession(
        user_id=user_id,
        role="Data Analyst",
        level="intermediate",
        topics=["SQL", "pandas"],
        total_questions=1,
        status="in_progress",
    )
    test_db.add(interview)
    test_db.flush()
    question = Question(
        session_id=interview.id,
        text="How would you use SQL to analyze a dataset?",
        topic="SQL",
        difficulty="medium",
        order_index=0,
        expected_key_points=["Use joins", "Check data quality"],
    )
    test_db.add(question)
    test_db.commit()
    return interview.id, question.id


def _mock_api_transcription(monkeypatch, tmp_path, text: str):
    settings = SimpleNamespace(
        AUDIO_DIR=str(tmp_path),
        MAX_AUDIO_SIZE_MB=1,
        MAX_AUDIO_DURATION_SECONDS=300,
        FFMPEG_TIMEOUT_SECONDS=10,
        FFMPEG_PATH="ffmpeg",
        WHISPER_PROVIDER="api",
        WHISPER_MODEL="base",
        OPENAI_API_KEY="test-key",
        KEEP_AUDIO=False,
    )
    monkeypatch.setattr(transcription_service, "get_settings", lambda: settings)
    monkeypatch.setattr(audio_utils, "get_settings", lambda: settings)
    monkeypatch.setattr(file_utils, "get_settings", lambda: settings)
    monkeypatch.setattr(
        transcription_service,
        "convert_audio_to_wav",
        lambda source, target: 2.5,
    )
    monkeypatch.setattr(transcription_service, "_is_silent", lambda path: False)
    prompts = []

    def mock_whisper(path, prompt):
        prompts.append(prompt)
        return {"text": text, "language": "en", "duration": 2.5}

    monkeypatch.setattr(transcription_service, "_transcribe_with_api", mock_whisper)
    return prompts


def test_transcribe_endpoint_returns_transcript_without_saving_answer(
    authenticated_client,
    authenticated_user,
    test_db,
    monkeypatch,
    tmp_path,
) -> None:
    """A valid upload is transcribed with question hints, without submitting an answer."""
    session_id, question_id = _create_interview_question(test_db, authenticated_user.id)
    prompts = _mock_api_transcription(monkeypatch, tmp_path, "A SQL answer.")

    response = authenticated_client.post(
        "/api/v1/transcribe",
        data={"session_id": session_id, "question_id": question_id},
        files={"audio": ("answer.webm", b"audio bytes", "audio/webm")},
    )

    assert response.status_code == 200
    assert response.json()["transcript"] == "A SQL answer."
    assert response.json()["audio_path"] is None
    assert prompts
    assert "SQL" in prompts[0]
    assert "pandas" in prompts[0]
    assert "Data Analyst" in prompts[0]
    assert len(prompts[0]) <= 240
    assert test_db.scalar(select(Answer.id)) is None
    assert list(tmp_path.rglob("*.webm")) == []
    assert list(tmp_path.rglob("*.wav")) == []


def test_transcribe_endpoint_rejects_empty_whisper_transcript(
    authenticated_client,
    authenticated_user,
    test_db,
    monkeypatch,
    tmp_path,
) -> None:
    session_id, question_id = _create_interview_question(test_db, authenticated_user.id)
    _mock_api_transcription(monkeypatch, tmp_path, "  ")

    response = authenticated_client.post(
        "/api/v1/transcribe",
        data={"session_id": session_id, "question_id": question_id},
        files={"audio": ("answer.webm", b"audio bytes", "audio/webm")},
    )

    assert response.status_code == 422
    assert "We could not hear anything, please try again" in response.json()["error"]["message"]


def test_transcribe_api_without_key_suggests_local_provider(
    authenticated_client,
    authenticated_user,
    test_db,
    monkeypatch,
    tmp_path,
) -> None:
    session_id, question_id = _create_interview_question(test_db, authenticated_user.id)
    settings = SimpleNamespace(
        AUDIO_DIR=str(tmp_path),
        MAX_AUDIO_SIZE_MB=1,
        MAX_AUDIO_DURATION_SECONDS=300,
        FFMPEG_TIMEOUT_SECONDS=10,
        FFMPEG_PATH="ffmpeg",
        WHISPER_PROVIDER="api",
        OPENAI_API_KEY="",
        KEEP_AUDIO=False,
    )
    monkeypatch.setattr(transcription_service, "get_settings", lambda: settings)
    monkeypatch.setattr(audio_utils, "get_settings", lambda: settings)
    monkeypatch.setattr(file_utils, "get_settings", lambda: settings)
    monkeypatch.setattr(
        transcription_service,
        "convert_audio_to_wav",
        lambda source, target: 2.5,
    )
    monkeypatch.setattr(transcription_service, "_is_silent", lambda path: False)

    response = authenticated_client.post(
        "/api/v1/transcribe",
        data={"session_id": session_id, "question_id": question_id},
        files={"audio": ("answer.webm", b"audio bytes", "audio/webm")},
    )

    assert response.status_code == 502
    message = response.json()["error"]["message"]
    assert "needs an OpenAI API key" in message
    assert "WHISPER_PROVIDER=local" in message


def test_transcribe_hint_includes_resume_profile_skills(
    authenticated_client,
    authenticated_user,
    test_db,
    monkeypatch,
    tmp_path,
) -> None:
    session_id, question_id = _create_interview_question(test_db, authenticated_user.id)
    interview = test_db.get(InterviewSession, session_id)
    assert interview is not None
    resume = Resume(
        user_id=authenticated_user.id,
        original_filename="test-resume.pdf",
        file_path="unused",
        extracted_text="synthetic test profile",
        parsed_profile={
            "name": "Example Candidate",
            "summary": "Synthetic profile for a test.",
            "skills": ["FastAPI", "PostgreSQL"],
            "projects": [],
            "experience": [],
            "education": [],
        },
    )
    test_db.add(resume)
    test_db.flush()
    interview.mode = "resume"
    interview.resume_id = resume.id
    test_db.commit()
    prompts = _mock_api_transcription(monkeypatch, tmp_path, "A SQL answer.")

    response = authenticated_client.post(
        "/api/v1/transcribe",
        data={"session_id": session_id, "question_id": question_id},
        files={"audio": ("answer.webm", b"audio bytes", "audio/webm")},
    )

    assert response.status_code == 200
    assert prompts
    assert "FastAPI" in prompts[0]
    assert "PostgreSQL" in prompts[0]
    assert "SQL" in prompts[0]
    assert "Data Analyst" in prompts[0]


def test_transcribe_endpoint_rejects_bad_file_type(
    authenticated_client,
    authenticated_user,
    test_db,
) -> None:
    session_id, question_id = _create_interview_question(test_db, authenticated_user.id)

    response = authenticated_client.post(
        "/api/v1/transcribe",
        data={"session_id": session_id, "question_id": question_id},
        files={"audio": ("answer.exe", b"not audio", "application/octet-stream")},
    )

    assert response.status_code == 422
    assert "Unsupported audio file type" in response.json()["error"]["message"]


def test_transcribe_endpoint_rejects_oversized_upload(
    authenticated_client,
    authenticated_user,
    test_db,
    monkeypatch,
    tmp_path,
) -> None:
    session_id, question_id = _create_interview_question(test_db, authenticated_user.id)
    _mock_api_transcription(monkeypatch, tmp_path, "This should not reach Whisper.")

    response = authenticated_client.post(
        "/api/v1/transcribe",
        data={"session_id": session_id, "question_id": question_id},
        files={
            "audio": (
                "answer.webm",
                b"x" * (1024 * 1024 + 1),
                "audio/webm",
            )
        },
    )

    assert response.status_code == 422
    assert "too large" in response.json()["error"]["message"]


def test_transcribe_endpoint_hides_another_users_session(
    authenticated_client,
    authenticated_user,
    test_db,
    monkeypatch,
) -> None:
    other_user = User(
        email="transcription-owner@example.test",
        full_name="Other Owner",
        hashed_password="not-used",
    )
    test_db.add(other_user)
    test_db.commit()
    session_id, question_id = _create_interview_question(test_db, other_user.id)
    upload_called = False

    async def fail_if_transcription_starts(*args, **kwargs):
        nonlocal upload_called
        upload_called = True
        raise AssertionError("Foreign-session uploads must not be transcribed")

    monkeypatch.setattr(transcription_service, "transcribe_upload", fail_if_transcription_starts)

    response = authenticated_client.post(
        "/api/v1/transcribe",
        data={"session_id": session_id, "question_id": question_id},
        files={"audio": ("answer.webm", b"audio bytes", "audio/webm")},
    )

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "NOT_FOUND"
    assert not upload_called


def test_voice_answer_without_retained_audio_is_evaluated(
    authenticated_client,
    authenticated_user,
    test_db,
    mock_llm,
) -> None:
    """The reviewed transcript can use S6 evaluation when audio retention is off."""
    session_id, question_id = _create_interview_question(test_db, authenticated_user.id)

    response = authenticated_client.post(
        f"/api/v1/interviews/{session_id}/questions/{question_id}/answer",
        json={
            "text": "I would use a SQL join and check the data quality.",
            "time_taken_seconds": 18,
            "input_type": "voice",
        },
    )

    assert response.status_code == 201
    assert response.json()["answer"]["input_type"] == "voice"
    assert response.json()["answer"]["audio_path"] is None
    assert response.json()["evaluation"]["overall_score"] == 7.0
    assert mock_llm.call_count >= 1


def test_validate_audio_upload_rejects_invalid_file_type() -> None:
    """Files outside the supported audio formats are rejected."""
    with pytest.raises(AudioUploadError, match="Unsupported audio file type"):
        audio_utils.validate_audio_upload("answer.exe", "application/octet-stream", 1024)


def test_validate_audio_upload_rejects_oversized_file(monkeypatch) -> None:
    """Uploads larger than the configured maximum are rejected."""
    monkeypatch.setattr(
        audio_utils,
        "get_settings",
        lambda: SimpleNamespace(MAX_AUDIO_SIZE_MB=1),
    )

    with pytest.raises(AudioUploadError, match="too large"):
        audio_utils.validate_audio_upload(
            "answer.wav",
            "audio/wav",
            1024 * 1024 + 1,
        )


def test_configured_ffmpeg_path_resolves_ffmpeg_and_ffprobe(
    monkeypatch,
    tmp_path,
) -> None:
    ffmpeg_path = tmp_path / "ffmpeg.exe"
    ffprobe_path = tmp_path / "ffprobe.exe"
    ffmpeg_path.touch()
    ffprobe_path.touch()
    monkeypatch.setattr(
        audio_utils,
        "get_settings",
        lambda: SimpleNamespace(FFMPEG_PATH=str(ffmpeg_path)),
    )

    assert audio_utils._resolve_audio_tool("ffmpeg") == str(ffmpeg_path)
    assert audio_utils._resolve_audio_tool("ffprobe") == str(ffprobe_path)


def test_missing_ffmpeg_error_includes_windows_install_steps(
    monkeypatch,
    tmp_path,
) -> None:
    monkeypatch.setattr(
        audio_utils,
        "get_settings",
        lambda: SimpleNamespace(
            FFMPEG_PATH="ffmpeg",
            FFMPEG_TIMEOUT_SECONDS=10,
        ),
    )
    monkeypatch.setattr(audio_utils.shutil, "which", lambda _tool: None)

    with pytest.raises(audio_utils.AudioToolsUnavailableError) as error:
        audio_utils.convert_audio_to_wav(
            tmp_path / "answer.webm",
            tmp_path / "answer.wav",
        )

    assert "winget install ffmpeg" in str(error.value)
    assert "FFMPEG_PATH" in str(error.value)
