"""Resume persistence, parsing, ownership, and activation logic."""

import logging
from pathlib import Path

from fastapi import HTTPException, status
from sqlalchemy import select, update
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.models.interview_session import InterviewSession
from app.models.resume import Resume
from app.schemas.resume import ResumeProfile
from app.services.llm_service import llm_service
from app.services.prompts import RESUME_PARSE
from app.utils.resume_utils import (
    ResumeUploadError,
    create_resume_file_path,
    extract_resume_text,
    resolve_resume_file_path,
    store_resume_file_path,
    validate_resume_upload,
)

MAX_RESUME_TEXT_CHARS = 24_000
logger = logging.getLogger(__name__)


def _remove_partial_file(file_path: Path) -> None:
    """Best-effort cleanup that logs only the failure type, never file content."""
    try:
        if file_path.exists():
            file_path.unlink()
    except OSError as exc:
        logger.error(
            "Resume file cleanup failed (cause=%s)",
            type(exc).__name__,
        )


class ResumeParseError(RuntimeError):
    """Raised when a resume was stored but could not be parsed."""


class ResumeStorageError(RuntimeError):
    """Raised when private resume data cannot be saved or removed safely."""


def parse_resume(text: str) -> ResumeProfile:
    """Parse bounded resume text into the locally validated profile schema."""
    prompt = RESUME_PARSE.format(resume_text=text[:MAX_RESUME_TEXT_CHARS])
    try:
        profile = llm_service.generate_json(
            prompt,
            ResumeProfile,
            suppress_sensitive_logs=True,
        )
        return ResumeProfile.model_validate(profile)
    except Exception:
        raise ResumeParseError(
            "The resume was uploaded, but its profile could not be parsed."
        ) from None


def create_resume(
    db: Session,
    user_id: int,
    filename: str,
    content: bytes,
) -> Resume:
    """Validate, extract, parse, and persist one private resume."""
    safe_filename = validate_resume_upload(filename, content)
    extracted_text = extract_resume_text(content, Path(safe_filename).suffix)
    parsed_profile: ResumeProfile | None = None
    parse_error: ResumeParseError | None = None
    try:
        parsed_profile = parse_resume(extracted_text)
    except ResumeParseError as exc:
        parse_error = exc

    extension = Path(safe_filename).suffix
    file_path = create_resume_file_path(user_id, extension)
    try:
        file_path.write_bytes(content)
        stored_path = store_resume_file_path(file_path)
    except (OSError, ResumeUploadError) as exc:
        _remove_partial_file(file_path)
        logger.error(
            "Resume file persistence failed (cause=%s)",
            type(exc).__name__,
        )
        raise ResumeStorageError("The resume could not be saved.") from None

    is_active = False
    if parsed_profile is not None:
        active_resume = db.scalar(
            select(Resume.id).where(
                Resume.user_id == user_id,
                Resume.is_active.is_(True),
            )
        )
        is_active = active_resume is None

    resume = Resume(
        user_id=user_id,
        original_filename=safe_filename,
        file_path=stored_path,
        extracted_text=extracted_text,
        parsed_profile=(
            parsed_profile.model_dump(mode="json")
            if parsed_profile is not None
            else None
        ),
        is_active=is_active,
    )
    db.add(resume)
    try:
        db.commit()
        db.refresh(resume)
    except SQLAlchemyError as exc:
        db.rollback()
        _remove_partial_file(file_path)
        logger.error(
            "Resume database persistence failed (cause=%s)",
            type(exc).__name__,
        )
        raise ResumeStorageError("The resume could not be saved.") from None

    if parse_error is not None:
        raise ResumeParseError(str(parse_error)) from None
    return resume


def list_resumes(db: Session, user_id: int) -> list[Resume]:
    """List only the authenticated user's resumes, newest first."""
    return list(
        db.scalars(
            select(Resume)
            .where(Resume.user_id == user_id)
            .order_by(Resume.created_at.desc(), Resume.id.desc())
        ).all()
    )


def get_resume_for_user(db: Session, resume_id: int, user_id: int) -> Resume:
    """Return a resume only when it belongs to the requesting user."""
    resume = db.scalar(
        select(Resume).where(
            Resume.id == resume_id,
            Resume.user_id == user_id,
        )
    )
    if resume is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Resume was not found",
        )
    return resume


def activate_resume(db: Session, resume_id: int, user_id: int) -> Resume:
    """Make one parsed resume the user's active resume."""
    resume = get_resume_for_user(db, resume_id, user_id)
    if resume.parsed_profile is None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This resume has no parsed profile and cannot be activated",
        )
    db.execute(
        update(Resume)
        .where(Resume.user_id == user_id)
        .values(is_active=False)
    )
    resume.is_active = True
    db.commit()
    db.refresh(resume)
    return resume


def delete_resume(db: Session, resume_id: int, user_id: int) -> None:
    """Delete an owned resume, its file, and session references."""
    resume = get_resume_for_user(db, resume_id, user_id)
    try:
        file_path = resolve_resume_file_path(
            user_id,
            resume.file_path,
            must_exist=False,
        )
    except ResumeUploadError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="The saved resume could not be deleted safely",
        ) from exc

    try:
        if file_path.exists():
            file_path.unlink()
    except OSError as exc:
        logger.error(
            "Resume file deletion failed (cause=%s)",
            type(exc).__name__,
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="The resume file could not be deleted",
        ) from None

    was_active = resume.is_active
    db.execute(
        update(InterviewSession)
        .where(InterviewSession.resume_id == resume.id)
        .values(resume_id=None, resume_question_ratio=0)
    )
    db.delete(resume)
    if was_active:
        replacement = db.scalar(
            select(Resume)
            .where(
                Resume.user_id == user_id,
                Resume.id != resume.id,
                Resume.parsed_profile.is_not(None),
            )
            .order_by(Resume.created_at.desc(), Resume.id.desc())
            .limit(1)
        )
        if replacement is not None:
            replacement.is_active = True
    db.commit()


def ensure_resume_is_usable(resume: Resume, ratio: int) -> ResumeProfile | None:
    """Validate that a selected resume can supply profile-based questions."""
    if ratio == 0:
        return None
    if resume.parsed_profile is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="The selected resume does not have a parsed profile",
        )
    try:
        profile = ResumeProfile.model_validate(resume.parsed_profile)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="The selected resume profile is unavailable",
        ) from exc
    if not profile.skills and not profile.projects:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="The selected resume has no projects or skills for questions",
        )
    return profile
