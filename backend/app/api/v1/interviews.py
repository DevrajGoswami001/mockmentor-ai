"""Protected, user-scoped interview session endpoints."""

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db
from app.models.interview_session import InterviewSession
from app.models.question import Question
from app.models.user import User
from app.schemas.interview import (
    InterviewCreateRequest,
    InterviewSessionOut,
    QuestionProgressOut,
)
from app.schemas.question import QuestionOut
from app.services import interview_service

router = APIRouter()


@router.post(
    "",
    response_model=InterviewSessionOut,
    status_code=status.HTTP_201_CREATED,
)
def create_interview(
    request: InterviewCreateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> InterviewSession:
    """Create an interview session for the authenticated user."""
    return interview_service.create_session(db, current_user.id, request)


@router.post("/{session_id}/start", response_model=InterviewSessionOut)
def start_interview(
    session_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> InterviewSession:
    """Generate the questions and start the requested session."""
    return interview_service.start_session(db, session_id, current_user.id)


@router.get(
    "/{session_id}/next-question",
    response_model=QuestionOut | None,
)
def next_question(
    session_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Question | None:
    """Return one safe question at a time for the authenticated user."""
    return interview_service.get_next_question(db, session_id, current_user.id)


@router.post("/{session_id}/end", response_model=InterviewSessionOut)
def end_interview(
    session_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> InterviewSession:
    """Complete an active interview session."""
    return interview_service.end_session(db, session_id, current_user.id)


@router.get(
    "/{session_id}/progress",
    response_model=QuestionProgressOut,
)
def get_interview_progress(
    session_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> QuestionProgressOut:
    """Return progress for the authenticated user's interview session."""
    return interview_service.get_question_progress(db, session_id, current_user.id)


@router.delete(
    "/{session_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_interview(
    session_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Response:
    """Delete the authenticated user's interview session and its data."""
    interview_service.delete_session(db, session_id, current_user.id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("", response_model=list[InterviewSessionOut])
def list_interviews(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[InterviewSession]:
    """List only the authenticated user's interview sessions."""
    return interview_service.list_sessions(db, current_user.id)


@router.get("/{session_id}", response_model=InterviewSessionOut)
def get_interview(
    session_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> InterviewSession:
    """Return session metadata if the session belongs to the user."""
    return interview_service.get_session_for_user(db, session_id, current_user.id)
