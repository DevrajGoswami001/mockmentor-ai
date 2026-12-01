"""Interview session lifecycle and user-scoped data access."""

from datetime import datetime, timezone

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.answer import Answer
from app.models.evaluation import Evaluation
from app.models.interview_session import InterviewSession
from app.models.question import Question
from app.models.resume import Resume
from app.models.role import Role
from app.schemas.interview import InterviewCreateRequest, QuestionProgressOut
from app.services.question_service import (
    QuestionGenerationError,
    generate_questions,
)
from app.services.resume_service import ensure_resume_is_usable


def create_session(
    db: Session,
    user_id: int,
    request: InterviewCreateRequest,
) -> InterviewSession:
    """Create a session after validating its role and selected topics."""
    if request.mode == "resume":
        if request.resume_id is None:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Choose a parsed resume for a resume-only interview",
            )
        resume_question_ratio = 100
    else:
        if not request.topics:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Choose at least one topic for a role-based interview",
            )
        if len(set(request.topics)) != len(request.topics):
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Topics must not contain duplicates",
            )
        if request.resume_question_ratio > 70:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Resume question ratio must be between 0 and 70",
            )
        if request.resume_question_ratio > 0 and request.resume_id is None:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Choose a resume to include resume-based questions",
            )
        resume_question_ratio = request.resume_question_ratio

    role = db.scalar(
        select(Role).where((Role.id == request.role) | (Role.name == request.role))
    )
    if role is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Role '{request.role}' was not found",
        )

    if request.mode == "role":
        unavailable_topics = sorted(set(request.topics) - set(role.topics))
        if unavailable_topics:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Selected topics are not available for this role: "
                + ", ".join(unavailable_topics),
            )

    resume = None
    if request.resume_id is not None:
        resume = db.scalar(
            select(Resume).where(
                Resume.id == request.resume_id,
                Resume.user_id == user_id,
            )
        )
        if resume is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Resume was not found",
            )
        if request.mode == "resume":
            ensure_resume_is_usable(resume, 100)
        elif resume_question_ratio > 0:
            ensure_resume_is_usable(resume, resume_question_ratio)

    interview = InterviewSession(
        user_id=user_id,
        role=role.name,
        level=request.level,
        topics=request.topics if request.mode == "role" else [],
        total_questions=request.total_questions,
        mode=request.mode,
        resume_id=resume.id if resume is not None else None,
        resume=resume,
        resume_question_ratio=resume_question_ratio,
        status="created",
    )
    db.add(interview)
    db.commit()
    db.refresh(interview)
    return interview


def get_session_for_user(
    db: Session,
    session_id: int,
    user_id: int,
) -> InterviewSession:
    """Return a session only when it belongs to the requesting user."""
    interview = db.scalar(
        select(InterviewSession)
        .where(
            InterviewSession.id == session_id,
            InterviewSession.user_id == user_id,
        )
    )
    if interview is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Interview session was not found",
        )
    return interview


def start_session(
    db: Session,
    session_id: int,
    user_id: int,
) -> InterviewSession:
    """Generate and persist the session's questions, then mark it in progress."""
    interview = get_session_for_user(db, session_id, user_id)
    if interview.status != "created":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Only a newly created session can be started",
        )

    resume_profile = None
    effective_resume_ratio = (
        100 if interview.mode == "resume" else interview.resume_question_ratio
    )
    if interview.mode == "resume" or effective_resume_ratio > 0:
        if interview.resume_id is None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="The selected resume is no longer available",
            )
        resume = db.scalar(
            select(Resume).where(
                Resume.id == interview.resume_id,
                Resume.user_id == user_id,
            )
        )
        if resume is None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="The selected resume is no longer available",
            )
        resume_profile = ensure_resume_is_usable(
            resume,
            effective_resume_ratio,
        )

    try:
        generated = generate_questions(
            role=interview.role,
            level=interview.level,
            topics=interview.topics,
            count=interview.total_questions,
            resume_profile=resume_profile,
            resume_question_ratio=effective_resume_ratio,
            mode=interview.mode,
        )
    except QuestionGenerationError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=str(exc),
        ) from exc

    interview.questions.extend(
        Question(
            text=question.text,
            topic=question.topic,
            difficulty=question.difficulty,
            order_index=index,
            is_followup=False,
            expected_key_points=question.expected_key_points,
            source=question.source,
        )
        for index, question in enumerate(generated.questions)
    )
    interview.status = "in_progress"
    interview.started_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(interview)
    return interview


def get_next_question(
    db: Session,
    session_id: int,
    user_id: int,
) -> Question | None:
    """Return and mark the next not-yet-presented question for an active session."""
    interview = get_session_for_user(db, session_id, user_id)
    if interview.status != "in_progress":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Questions are available only while the session is in progress",
        )

    question = db.scalar(
        select(Question)
        .where(
            Question.session_id == interview.id,
            Question.status == "pending",
            Question.presented_at.is_(None),
        )
        .order_by(Question.order_index, Question.is_followup.desc(), Question.id)
        .limit(1)
    )
    if question is None:
        return None

    question.presented_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(question)
    return question


def get_question_progress(
    db: Session,
    session_id: int,
    user_id: int,
) -> QuestionProgressOut:
    """Return answer and skip counts for the session's primary questions."""
    interview = get_session_for_user(db, session_id, user_id)
    answered_count = db.scalar(
        select(func.count(Question.id)).where(
            Question.session_id == interview.id,
            Question.is_followup.is_(False),
            Question.status == "answered",
        )
    ) or 0
    skipped_count = db.scalar(
        select(func.count(Question.id)).where(
            Question.session_id == interview.id,
            Question.is_followup.is_(False),
            Question.status == "skipped",
        )
    ) or 0
    return QuestionProgressOut(
        answered_count=answered_count,
        skipped_count=skipped_count,
        completed_count=answered_count + skipped_count,
        total=interview.total_questions,
    )


def skip_question(
    db: Session,
    session_id: int,
    question_id: int,
    user_id: int,
) -> QuestionProgressOut:
    """Mark one pending question as skipped without creating answer data."""
    interview = get_session_for_user(db, session_id, user_id)
    if interview.status != "in_progress":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Questions can only be skipped in an in-progress session",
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
    if question.status != "pending":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Only pending questions can be skipped",
        )

    question.status = "skipped"
    db.commit()
    return get_question_progress(db, session_id, user_id)


def delete_session(db: Session, session_id: int, user_id: int) -> None:
    """Delete an owned session and its dependent questions and answers."""
    interview = get_session_for_user(db, session_id, user_id)
    answers = db.scalars(
        select(Answer).where(Answer.session_id == interview.id)
    ).all()
    for answer in answers:
        db.delete(answer)
    db.delete(interview)
    db.commit()


def end_session(
    db: Session,
    session_id: int,
    user_id: int,
) -> InterviewSession:
    """Complete an active interview and record its end time."""
    interview = get_session_for_user(db, session_id, user_id)
    if interview.status != "in_progress":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Only an in-progress session can be completed",
        )
    interview.status = "completed"
    interview.ended_at = datetime.now(timezone.utc)
    average_score = db.scalar(
        select(func.avg(Evaluation.overall_score))
        .join(Answer, Answer.id == Evaluation.answer_id)
        .where(
            Answer.session_id == interview.id,
            Answer.user_id == user_id,
        )
    )
    interview.overall_score = (
        round(float(average_score), 1) if average_score is not None else 0.0
    )
    db.commit()
    db.refresh(interview)
    return interview


def list_sessions(db: Session, user_id: int) -> list[InterviewSession]:
    """List sessions belonging to one user, newest first."""
    return list(
        db.scalars(
            select(InterviewSession)
            .where(InterviewSession.user_id == user_id)
            .order_by(InterviewSession.created_at.desc(), InterviewSession.id.desc())
        ).all()
    )
