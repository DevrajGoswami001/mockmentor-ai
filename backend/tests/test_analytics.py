"""Incremental topic statistics and empty-user analytics tests."""

import os
from datetime import datetime, timezone

from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

os.environ.setdefault("DATABASE_URL", "sqlite://")

import pytest
from fastapi.testclient import TestClient

from app.db.base import Base
from app.api.deps import get_current_user, get_db
from app.main import app
from app.models.answer import Answer
from app.models.evaluation import Evaluation
from app.models.interview_session import InterviewSession
from app.models.question import Question
from app.models.topic_stat import TopicStat
from app.models.user import User
from app.services import analytics_service


@pytest.fixture
def db_session():
    """Provide an isolated SQLite session with two users and one interview."""
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    test_session = sessionmaker(bind=engine, class_=Session)
    with test_session() as db:
        user = User(
            email="analytics@example.test",
            full_name="Analytics Test",
            hashed_password="unused",
        )
        other_user = User(
            email="other-analytics@example.test",
            full_name="Other Analytics Test",
            hashed_password="unused",
        )
        db.add_all([user, other_user])
        db.flush()
        interview = InterviewSession(
            user_id=user.id,
            role="Backend Developer",
            level="intermediate",
            topics=["APIs", "Databases"],
            total_questions=2,
        )
        db.add(interview)
        db.commit()
        db.refresh(user)
        db.refresh(other_user)
        db.refresh(interview)
        yield db, user.id, other_user.id, interview
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


def _record_evaluation(
    db: Session,
    user_id: int,
    interview: InterviewSession,
    *,
    topic: str,
    score: float,
    source: str = "role",
) -> Evaluation:
    """Persist one answer and attach a score to its topic statistic."""
    question = Question(
        session_id=interview.id,
        session=interview,
        text=f"How do you approach {topic}?",
        topic=topic,
        source=source,
        difficulty="medium",
        order_index=0,
        expected_key_points=["A relevant point"],
    )
    answer = Answer(
        question=question,
        session_id=interview.id,
        user_id=user_id,
        text="I explain the approach and give a relevant example.",
        input_type="text",
        time_taken_seconds=30,
    )
    evaluation = Evaluation(
        answer=answer,
        correctness=score,
        relevance=score,
        depth=score,
        clarity=score,
        overall_score=score,
        strengths=["Gave a relevant example."],
        weaknesses=[],
        missing_points=[],
        feedback="A relevant answer.",
        confidence="medium",
        improved_answer_example=(
            "I would first state the main approach. "
            "Then I would explain the relevant mechanism. "
            "I would mention a useful trade-off. "
            "Finally, I would give a concrete example."
        ),
        prompt_version="1.0",
    )
    db.add_all([question, answer, evaluation])
    analytics_service.update_topic_stats(db, evaluation)
    db.commit()
    return evaluation


def test_topic_stats_use_incremental_running_average(db_session) -> None:
    """Two answers update attempts, last score, and the arithmetic running average."""
    db, user_id, _, interview = db_session
    _record_evaluation(db, user_id, interview, topic="APIs", score=4.0)
    _record_evaluation(db, user_id, interview, topic="APIs", score=8.0)

    stat = db.scalar(
        select(TopicStat).where(
            TopicStat.user_id == user_id,
            TopicStat.role == interview.role,
            TopicStat.topic == "APIs",
        )
    )

    assert stat is not None
    assert stat.attempts == 2
    assert stat.average_score == 6.0
    assert stat.last_score == 8.0


def test_resume_topic_stats_are_separate_from_role_topics(db_session) -> None:
    db, user_id, _, interview = db_session
    _record_evaluation(db, user_id, interview, topic="Python", score=4.0)
    _record_evaluation(
        db,
        user_id,
        interview,
        topic="Python",
        source="resume",
        score=9.0,
    )

    stats = db.scalars(
        select(TopicStat)
        .where(TopicStat.user_id == user_id, TopicStat.topic == "Python")
        .order_by(TopicStat.source)
    ).all()

    assert [(stat.source, stat.attempts, stat.average_score) for stat in stats] == [
        ("resume", 1, 9.0),
        ("role", 1, 4.0),
    ]


def test_weak_topics_apply_threshold_attempts_and_user_scope(db_session) -> None:
    """Only topics below threshold with enough attempts for this user are returned."""
    db, user_id, other_user_id, _ = db_session
    db.add_all(
        [
            TopicStat(
                user_id=user_id,
                role="Backend Developer",
                topic="Weak",
                attempts=2,
                average_score=4.5,
                last_score=5.0,
            ),
            TopicStat(
                user_id=user_id,
                role="Backend Developer",
                topic="At threshold",
                attempts=2,
                average_score=6.0,
                last_score=6.0,
            ),
            TopicStat(
                user_id=user_id,
                role="Backend Developer",
                topic="Too few attempts",
                attempts=1,
                average_score=3.0,
                last_score=3.0,
            ),
            TopicStat(
                user_id=other_user_id,
                role="Backend Developer",
                topic="Other user's topic",
                attempts=5,
                average_score=1.0,
                last_score=1.0,
            ),
        ]
    )
    db.commit()

    topics = analytics_service.get_weak_topics(
        db,
        user_id,
        threshold=6.0,
        min_attempts=2,
    )

    assert [topic.topic for topic in topics] == ["Weak"]


def test_analytics_scores_remain_on_zero_to_ten_scale(db_session) -> None:
    db, user_id, _, interview = db_session
    _record_evaluation(db, user_id, interview, topic="APIs", score=7.5)
    assert analytics_service.get_score_trend(db, user_id) == []
    interview.status = "completed"
    interview.ended_at = datetime.now(timezone.utc)
    db.commit()

    assert analytics_service.get_overview(db, user_id)["average_score"] == 7.5
    assert analytics_service.get_overview(db, user_id)["completed_sessions"] == 1
    assert analytics_service.get_score_trend(db, user_id)[0]["score"] == 7.5
    assert analytics_service.get_score_trend(db, user_id)[0]["date"].tzinfo is not None


def test_skipped_questions_do_not_affect_evaluated_analytics(db_session) -> None:
    db, user_id, _, interview = db_session
    _record_evaluation(db, user_id, interview, topic="APIs", score=8.0)
    db.add(
        Question(
            session_id=interview.id,
            text="A skipped question?",
            topic="Databases",
            difficulty="medium",
            order_index=1,
            expected_key_points=["A point"],
            status="skipped",
        )
    )
    db.commit()

    overview = analytics_service.get_overview(db, user_id)

    assert overview["answers_evaluated"] == 1
    assert overview["skipped_count"] == 1
    assert overview["average_score"] == 8.0
    assert analytics_service.get_weak_topics(db, user_id) == []


def test_analytics_return_graceful_empty_user_values(db_session) -> None:
    """A user without sessions receives zero metrics and empty result collections."""
    db, _, user_id, _ = db_session

    overview = analytics_service.get_overview(db, user_id)

    assert overview == {
        "total_sessions": 0,
        "completed_sessions": 0,
        "answers_evaluated": 0,
        "skipped_count": 0,
        "average_score": 0.0,
        "best_topic": None,
        "weakest_topic": None,
    }
    assert analytics_service.get_score_trend(db, user_id) == []
    assert analytics_service.get_skill_breakdown(db, user_id) == {
        "correctness": 0.0,
        "relevance": 0.0,
        "depth": 0.0,
        "clarity": 0.0,
    }


def test_analytics_endpoints_return_empty_user_shapes(db_session) -> None:
    """All analytics routes return valid empty-state response shapes."""
    db, _, empty_user_id, _ = db_session
    empty_user = db.get(User, empty_user_id)
    assert empty_user is not None

    def override_get_db():
        yield db

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_current_user] = lambda: empty_user
    try:
        with TestClient(app) as client:
            overview = client.get("/api/v1/analytics/overview")
            trend = client.get("/api/v1/analytics/trend")
            weak_topics = client.get("/api/v1/analytics/weak-topics")
            skills = client.get("/api/v1/analytics/skills")

        assert overview.status_code == 200
        assert overview.json() == {
            "total_sessions": 0,
            "completed_sessions": 0,
            "answers_evaluated": 0,
            "skipped_count": 0,
            "average_score": 0.0,
            "best_topic": None,
            "weakest_topic": None,
        }
        assert trend.status_code == 200
        assert trend.json() == []
        assert weak_topics.status_code == 200
        assert weak_topics.json() == []
        assert skills.status_code == 200
        assert skills.json() == {
            "correctness": 0.0,
            "relevance": 0.0,
            "depth": 0.0,
            "clarity": 0.0,
        }
    finally:
        app.dependency_overrides.pop(get_db, None)
        app.dependency_overrides.pop(get_current_user, None)
