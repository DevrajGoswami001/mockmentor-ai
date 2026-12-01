"""Answer persistence and user-scoped interview validation."""

import logging

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session, joinedload

from app.models.answer import Answer
from app.models.evaluation import Evaluation
from app.models.question import Question
from app.schemas.answer import AnswerCreate, AnswerSubmissionOut
from app.services.analytics_service import update_topic_stats
from app.services.evaluation_service import EvaluationError, evaluate_answer
from app.services.followup_service import FollowUpError, decide_followup
from app.services.interview_service import (
    get_question_progress,
    get_session_for_user,
)
from app.utils.file_utils import AudioPathError, resolve_user_audio_path

logger = logging.getLogger(__name__)


def _build_submission(
    db: Session,
    answer: Answer,
    evaluation: Evaluation | None,
    *,
    evaluation_error_code: str | None = None,
    followup_error_code: str | None = None,
    followup_question: Question | None = None,
) -> AnswerSubmissionOut:
    progress = get_question_progress(db, answer.session_id, answer.user_id)
    next_pending_question = db.scalar(
        select(Question.id)
        .where(
            Question.session_id == answer.session_id,
            Question.status == "pending",
        )
        .limit(1)
    )
    return AnswerSubmissionOut(
        answer=answer,
        evaluation=evaluation,
        evaluation_error_code=evaluation_error_code,
        followup_error_code=followup_error_code,
        followup_question=followup_question,
        progress=progress,
        is_last_question=next_pending_question is None,
    )


def _evaluate_saved_answer(db: Session, answer: Answer) -> AnswerSubmissionOut:
    """Evaluate an already-persisted answer without risking its saved state."""
    question = answer.question
    try:
        evaluation = evaluate_answer(answer)
    except EvaluationError as exc:
        logger.warning(
            "Saved answer evaluation failed (cause=%s); answer content omitted",
            type(exc).__name__,
        )
        return _build_submission(
            db,
            answer,
            None,
            evaluation_error_code="evaluation_failed",
        )

    db.add(evaluation)
    update_topic_stats(db, evaluation)
    try:
        db.commit()
        db.refresh(answer)
        db.refresh(evaluation)
    except IntegrityError:
        db.rollback()
        existing = db.scalar(
            select(Answer)
            .options(joinedload(Answer.evaluation))
            .where(Answer.id == answer.id)
        )
        if existing is None or existing.evaluation is None:
            raise
        answer = existing
        evaluation = existing.evaluation

    followup_question = None
    followup_error_code = None
    if not question.is_followup:
        try:
            followup_question = decide_followup(
                db,
                question,
                answer,
                evaluation,
            )
            if followup_question is not None:
                db.commit()
                db.refresh(followup_question)
                db.refresh(evaluation)
        except FollowUpError as exc:
            logger.warning(
                "Answer follow-up failed (cause=%s); answer content omitted",
                type(exc).__name__,
            )
            db.rollback()
            followup_error_code = "followup_failed"
            answer = db.scalar(
                select(Answer)
                .options(joinedload(Answer.evaluation))
                .where(Answer.id == answer.id)
            ) or answer
            evaluation = answer.evaluation or evaluation
            followup_question = None
        except SQLAlchemyError as exc:
            logger.warning(
                "Answer follow-up persistence failed (cause=%s)",
                type(exc).__name__,
            )
            db.rollback()
            followup_error_code = "followup_failed"
            answer = db.scalar(
                select(Answer)
                .options(joinedload(Answer.evaluation))
                .where(Answer.id == answer.id)
            ) or answer
            evaluation = answer.evaluation or evaluation
            followup_question = None

    return _build_submission(
        db,
        answer,
        evaluation,
        followup_error_code=followup_error_code,
        followup_question=followup_question,
    )

def submit_text_answer(
    db: Session,
    session_id: int,
    question_id: int,
    user_id: int,
    request: AnswerCreate,
) -> AnswerSubmissionOut:
    """Save one answer after validating ownership and session state."""
    interview = get_session_for_user(db, session_id, user_id)
    if interview.status != "in_progress":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Answers can only be submitted to an in-progress session",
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

    audio_path = request.audio_path
    if request.input_type == "voice" and request.audio_path:
        try:
            resolve_user_audio_path(user_id, request.audio_path or "")
        except AudioPathError as exc:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=str(exc),
            ) from exc

    answer = Answer(
        question=question,
        question_id=question.id,
        session_id=interview.id,
        user_id=user_id,
        text=request.text,
        transcript=request.text if request.input_type == "voice" else None,
        audio_path=audio_path,
        input_type=request.input_type,
        time_taken_seconds=request.time_taken_seconds,
    )
    question.status = "answered"
    db.add(answer)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        # A concurrent submission may have passed the check above.
        duplicate = db.scalar(
            select(Answer.id).where(Answer.question_id == question.id)
        )
        if duplicate is None:
            raise
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This question has already been answered",
        )
    db.refresh(answer)
    return _evaluate_saved_answer(db, answer)


def retry_answer_evaluation(
    db: Session,
    answer_id: int,
    user_id: int,
) -> AnswerSubmissionOut:
    """Re-run evaluation for an owned answer whose evaluation is still missing."""
    answer = db.scalar(
        select(Answer)
        .options(joinedload(Answer.evaluation))
        .where(Answer.id == answer_id, Answer.user_id == user_id)
    )
    if answer is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Answer was not found",
        )

    if answer.evaluation is None:
        return _evaluate_saved_answer(db, answer)

    question = answer.question
    followup_question = None
    if not question.is_followup:
        followup_question = db.scalar(
            select(Question).where(
                Question.parent_question_id == question.id,
                Question.is_followup.is_(True),
            )
        )
    return _build_submission(
        db,
        answer,
        answer.evaluation,
        followup_question=followup_question,
    )
