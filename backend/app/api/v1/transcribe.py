"""Authenticated voice-answer transcription endpoint."""

import re

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db
from app.core.config import get_settings
from app.core.rate_limit import limiter
from app.models.answer import Answer
from app.models.question import Question
from app.models.resume import Resume
from app.models.user import User
from app.schemas.transcription import TranscriptionOut
from app.services.interview_service import get_session_for_user
from app.services.transcription_service import (
    NoSpeechDetectedError,
    TranscriptionError,
    transcribe_upload,
)
from app.utils.audio_utils import (
    AudioConversionError,
    AudioToolsUnavailableError,
    AudioUploadError,
)

router = APIRouter()
_QUESTION_STOP_WORDS = {
    "a", "an", "and", "are", "can", "could", "describe", "does", "do", "explain",
    "for", "from", "how", "in", "is", "of", "on", "should", "that", "the", "this",
    "to", "use", "what", "when", "where", "why", "with", "would", "you", "your",
}


def _validate_target(
    db: Session,
    session_id: int,
    question_id: int,
    user_id: int,
) -> list[str]:
    """Ensure the requested question belongs to the user's active interview."""
    interview = get_session_for_user(db, session_id, user_id)
    if interview.status != "in_progress":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Audio can only be transcribed for an in-progress session",
        )
    question = db.scalar(
        select(Question).where(
            Question.id == question_id,
            Question.session_id == interview.id,
        )
    )
    if question is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Question was not found in this interview session",
        )
    existing_answer = db.scalar(
        select(Answer.id).where(
            Answer.question_id == question.id,
            Answer.session_id == interview.id,
            Answer.user_id == user_id,
        )
    )
    if existing_answer is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This question has already been answered",
        )
    if question.status != "pending":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Only pending questions can be answered",
        )
    question_terms = [
        term
        for term in re.findall(r"[A-Za-z][A-Za-z0-9+#./-]*", question.text)
        if term.casefold() not in _QUESTION_STOP_WORDS
    ]
    hint_terms = [question.topic, interview.role, *question_terms[:12]]
    if interview.mode == "resume" and interview.resume_id is not None:
        resume = db.scalar(
            select(Resume).where(
                Resume.id == interview.resume_id,
                Resume.user_id == user_id,
            )
        )
        profile = resume.parsed_profile if resume is not None else None
        skills = profile.get("skills", []) if isinstance(profile, dict) else []
        if isinstance(skills, list):
            hint_terms.extend(
                skill.strip()
                for skill in skills[:8]
                if isinstance(skill, str) and skill.strip()
            )
    hint_terms.extend(interview.topics[:4])
    return hint_terms


@router.post("", response_model=TranscriptionOut)
@limiter.limit(get_settings().TRANSCRIBE_RATE_LIMIT)
async def transcribe_answer(
    request: Request,
    session_id: int = Form(...),
    question_id: int = Form(...),
    audio: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> TranscriptionOut:
    """Transcribe an answer recording without submitting or evaluating it."""
    hint_terms = _validate_target(db, session_id, question_id, current_user.id)
    try:
        result = await transcribe_upload(audio, current_user.id, hint_terms)
    except AudioUploadError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc
    except AudioToolsUnavailableError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc
    except AudioConversionError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc
    except NoSpeechDetectedError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc
    except TranscriptionError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=str(exc),
        ) from exc

    return TranscriptionOut(
        transcript=result["text"],
        language=result["language"],
        duration=result["duration"],
        audio_path=result["audio_path"],
    )
