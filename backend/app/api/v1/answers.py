"""User-scoped interview answer endpoints."""

from fastapi import APIRouter, Depends, Request, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db
from app.core.config import get_settings
from app.core.rate_limit import limiter
from app.models.user import User
from app.schemas.answer import AnswerCreate, AnswerSubmissionOut
from app.schemas.interview import QuestionProgressOut
from app.services import answer_service
from app.services import interview_service

router = APIRouter()
retry_router = APIRouter()


@router.post(
    "/{session_id}/questions/{question_id}/answer",
    response_model=AnswerSubmissionOut,
    status_code=status.HTTP_201_CREATED,
)
@limiter.limit(get_settings().ANSWER_RATE_LIMIT)
def submit_answer(
    session_id: int,
    question_id: int,
    request: Request,
    payload: AnswerCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> AnswerSubmissionOut:
    """Persist a text or voice answer and return its validated evaluation."""
    return answer_service.submit_text_answer(
        db,
        session_id,
        question_id,
        current_user.id,
        payload,
    )


@router.post(
    "/{session_id}/questions/{question_id}/skip",
    response_model=QuestionProgressOut,
)
def skip_question(
    session_id: int,
    question_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> QuestionProgressOut:
    """Skip a pending question without creating an answer or evaluation."""
    return interview_service.skip_question(
        db,
        session_id,
        question_id,
        current_user.id,
    )


@retry_router.post(
    "/{answer_id}/evaluate",
    response_model=AnswerSubmissionOut,
)
@limiter.limit(get_settings().ANSWER_RATE_LIMIT)
def retry_evaluation(
    answer_id: int,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> AnswerSubmissionOut:
    """Retry evaluation for an answer owned by the authenticated user."""
    return answer_service.retry_answer_evaluation(
        db,
        answer_id,
        current_user.id,
    )
