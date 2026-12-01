"""User-scoped performance analytics and incremental topic statistics."""

from datetime import timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.answer import Answer
from app.models.evaluation import Evaluation
from app.models.interview_session import InterviewSession
from app.models.question import Question
from app.models.topic_stat import TopicStat


def update_topic_stats(db: Session, evaluation: Evaluation) -> TopicStat:
    """Incrementally update a source-specific topic average for an evaluation."""
    answer = evaluation.answer
    question = answer.question
    session = question.session
    stat = db.scalar(
        select(TopicStat).where(
            TopicStat.user_id == answer.user_id,
            TopicStat.role == session.role,
            TopicStat.topic == question.topic,
            TopicStat.source == question.source,
        )
    )
    if stat is None:
        stat = TopicStat(
            user_id=answer.user_id,
            role=session.role,
            topic=question.topic,
            source=question.source,
            attempts=0,
            average_score=0.0,
            last_score=0.0,
        )
        db.add(stat)

    stat.average_score = (
        stat.average_score * stat.attempts + evaluation.overall_score
    ) / (stat.attempts + 1)
    stat.attempts += 1
    stat.last_score = evaluation.overall_score
    return stat


def get_weak_topics(
    db: Session,
    user_id: int,
    threshold: float = 6.0,
    min_attempts: int = 2,
) -> list[TopicStat]:
    """Return sufficiently practiced topics below the score threshold, weakest first."""
    return list(
        db.scalars(
            select(TopicStat)
            .where(
                TopicStat.user_id == user_id,
                TopicStat.average_score < threshold,
                TopicStat.attempts >= min_attempts,
            )
            .order_by(
                TopicStat.average_score,
                TopicStat.topic,
                TopicStat.source,
                TopicStat.role,
            )
        ).all()
    )


def get_strong_topics(db: Session, user_id: int) -> list[TopicStat]:
    """Return all practiced topics ordered from strongest to weakest."""
    return list(
        db.scalars(
            select(TopicStat)
            .where(TopicStat.user_id == user_id, TopicStat.attempts > 0)
            .order_by(TopicStat.average_score.desc(), TopicStat.topic, TopicStat.source)
        ).all()
    )


def get_score_trend(db: Session, user_id: int) -> list[dict[str, object]]:
    """Return the saved score for every completed session in chronological order."""
    rows = db.execute(
        select(
            InterviewSession.id,
            InterviewSession.role,
            InterviewSession.created_at,
            InterviewSession.ended_at,
            func.coalesce(
                InterviewSession.overall_score,
                func.avg(Evaluation.overall_score),
            ).label("score"),
        )
        .outerjoin(
            Answer,
            (Answer.session_id == InterviewSession.id)
            & (Answer.user_id == user_id),
        )
        .outerjoin(Evaluation, Evaluation.answer_id == Answer.id)
        .where(
            InterviewSession.user_id == user_id,
            InterviewSession.status == "completed",
        )
        .group_by(
            InterviewSession.id,
            InterviewSession.role,
            InterviewSession.created_at,
            InterviewSession.ended_at,
            InterviewSession.overall_score,
        )
        .order_by(InterviewSession.created_at, InterviewSession.id)
    ).all()
    result = []
    for row in rows:
        date = row.ended_at or row.created_at
        if date.tzinfo is None or date.utcoffset() is None:
            date = date.replace(tzinfo=timezone.utc)
        else:
            date = date.astimezone(timezone.utc)
        result.append({
            "session_id": row.id,
            "role": row.role,
            "date": date,
            "score": round(float(row.score), 1) if row.score is not None else 0.0,
        })
    return result


def get_skill_breakdown(db: Session, user_id: int) -> dict[str, float]:
    """Return the user's average score for each rubric dimension on a 0-10 scale."""
    row = db.execute(
        select(
            func.avg(Evaluation.correctness).label("correctness"),
            func.avg(Evaluation.relevance).label("relevance"),
            func.avg(Evaluation.depth).label("depth"),
            func.avg(Evaluation.clarity).label("clarity"),
        )
        .join(Answer, Answer.id == Evaluation.answer_id)
        .where(Answer.user_id == user_id)
    ).one()
    return {
        dimension: round(float(value), 1) if value is not None else 0.0
        for dimension, value in row._mapping.items()
    }


def get_overview(db: Session, user_id: int) -> dict[str, object]:
    """Summarize session, answer, and topic performance for one user."""
    total_sessions = db.scalar(
        select(func.count(InterviewSession.id)).where(
            InterviewSession.user_id == user_id
        )
    )
    completed_sessions = db.scalar(
        select(func.count(InterviewSession.id)).where(
            InterviewSession.user_id == user_id,
            InterviewSession.status == "completed",
        )
    )
    answers_evaluated = db.scalar(
        select(func.count(Evaluation.id))
        .join(Answer, Answer.id == Evaluation.answer_id)
        .where(Answer.user_id == user_id)
    )
    skipped_count = db.scalar(
        select(func.count(Question.id))
        .join(InterviewSession, InterviewSession.id == Question.session_id)
        .where(
            InterviewSession.user_id == user_id,
            Question.status == "skipped",
        )
    )
    average_score = db.scalar(
        select(func.avg(Evaluation.overall_score))
        .join(Answer, Answer.id == Evaluation.answer_id)
        .where(Answer.user_id == user_id)
    )
    stats = get_strong_topics(db, user_id)
    weakest = min(stats, key=lambda stat: (stat.average_score, stat.topic), default=None)
    return {
        "total_sessions": total_sessions or 0,
        "completed_sessions": completed_sessions or 0,
        "answers_evaluated": answers_evaluated or 0,
        "skipped_count": skipped_count or 0,
        "average_score": round(float(average_score), 1)
        if average_score is not None
        else 0.0,
        "best_topic": max(stats, key=lambda stat: stat.average_score, default=None),
        "weakest_topic": weakest,
    }
