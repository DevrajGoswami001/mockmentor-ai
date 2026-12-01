"""Final report generation, caching, score calculations, and access tests."""

import os

from fastapi import HTTPException
import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

os.environ.setdefault("DATABASE_URL", "sqlite://")

from app.db.base import Base
from app.models.answer import Answer
from app.models.evaluation import Evaluation
from app.models.interview_session import InterviewSession
from app.models.question import Question
from app.models.user import User
from app.schemas.report import ImprovementDay, ReportContent, ResumeInsights
from app.services import report_service


@pytest.fixture
def report_db():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    test_session = sessionmaker(bind=engine, class_=Session)
    with test_session() as db:
        user = User(
            email="report@example.test",
            full_name="Report Test",
            hashed_password="unused",
        )
        other_user = User(
            email="other-report@example.test",
            full_name="Other Report Test",
            hashed_password="unused",
        )
        db.add_all([user, other_user])
        db.flush()
        interview = InterviewSession(
            user_id=user.id,
            role="Backend Developer",
            level="intermediate",
            topics=["APIs"],
            total_questions=2,
            status="completed",
        )
        db.add(interview)
        db.flush()
        question = Question(
            session=interview,
            text="How would you design a reusable API?",
            topic="APIs",
            difficulty="medium",
            order_index=0,
            expected_key_points=["Versioning"],
        )
        answer = Answer(
            question=question,
            session_id=interview.id,
            user_id=user.id,
            text="I would version the API and explain the compatibility trade-offs.",
            input_type="text",
            time_taken_seconds=30,
        )
        evaluation = Evaluation(
            answer=answer,
            correctness=8,
            relevance=7,
            depth=7,
            clarity=8,
            overall_score=7.5,
            confidence="medium",
            strengths=["Explained versioning."],
            weaknesses=["Could add a concrete example."],
            missing_points=[],
            feedback="The answer described versioning and compatibility.",
            improved_answer_example=(
                "I would version the endpoints carefully. "
                "I would preserve compatibility for existing clients. "
                "I would document the migration path. "
                "I would verify compatibility with automated tests."
            ),
            prompt_version="1.0",
        )
        db.add_all([question, answer, evaluation])
        db.commit()
        yield db, user.id, other_user.id, interview.id
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


def _report_content(*, resume: bool = False) -> ReportContent:
    return ReportContent(
        summary="The candidate explained API versioning with a concrete trade-off.",
        overall_assessment="The answer was relevant, with room for a specific example.",
        top_strengths=["They said they would preserve compatibility for clients."],
        key_weaknesses=["They did not give a migration example."],
        topic_wise_feedback=[
            {
                "topic": "APIs",
                "score_comment": "The answer covered versioning, but not a rollout example.",
                "advice": "Explain a concrete compatibility and migration scenario.",
            }
        ],
        resume_insights=(
            ResumeInsights(
                convincingly_explained=["The candidate explained the Inventory API."],
                vague_or_unsubstantiated=["The claimed performance impact was not quantified."],
            )
            if resume
            else None
        ),
        recommended_topics_to_study=["API compatibility"],
        seven_day_improvement_plan=[
            ImprovementDay(
                day=day,
                focus=f"Practice focus {day}",
                tasks=["Write and explain one example."],
            )
            for day in range(1, 8)
        ],
    )


def test_report_computes_numbers_in_code_and_caches_until_new_evaluation(
    report_db,
    monkeypatch,
) -> None:
    db, user_id, _, session_id = report_db
    call_count = 0

    def generate_json(_prompt, schema, **kwargs):
        nonlocal call_count
        assert schema is ReportContent
        assert '"role": "Backend Developer"' in _prompt
        assert kwargs["temperature"] == 0.2
        assert kwargs["suppress_sensitive_logs"] is True
        call_count += 1
        return _report_content()

    monkeypatch.setattr(report_service.llm_service, "generate_json", generate_json)

    report = report_service.generate_report(db, session_id, user_id)
    cached_report = report_service.generate_report(db, session_id, user_id)

    assert report.overall_score == 7.5
    assert report.dimension_averages.model_dump() == {
        "correctness": 8.0,
        "relevance": 7.0,
        "depth": 7.0,
        "clarity": 8.0,
    }
    assert report.topic_averages[0].average_score == 7.5
    assert report.topic_averages[0].attempts == 1
    assert report.answered_count == 1
    assert report.evaluated_count == 1
    assert report.questions[0].evaluation is not None
    assert cached_report.summary == report.summary
    assert call_count == 1

    interview = db.scalar(
        select(InterviewSession).where(InterviewSession.id == session_id)
    )
    assert interview is not None
    assert interview.overall_score == 7.5
    assert "_evaluation_ids" in interview.report_data
    assert "overall_score" not in interview.report_data

    next_question = Question(
        session_id=session_id,
        text="How do you monitor an API?",
        topic="APIs",
        difficulty="medium",
        order_index=1,
        expected_key_points=["Monitoring"],
    )
    next_answer = Answer(
        question=next_question,
        session_id=session_id,
        user_id=user_id,
        text="I monitor latency and errors with explicit service-level targets.",
        input_type="text",
        time_taken_seconds=30,
    )
    next_evaluation = Evaluation(
        answer=next_answer,
        correctness=6,
        relevance=6,
        depth=6,
        clarity=6,
        overall_score=6.0,
        confidence="medium",
        strengths=["Mentioned latency."],
        weaknesses=[],
        missing_points=[],
        feedback="A relevant monitoring answer.",
        improved_answer_example=(
            "I would define a latency target first. "
            "I would measure errors and request volume. "
            "I would alert when a service target is missed. "
            "I would verify the alert with a realistic test."
        ),
        prompt_version="1.0",
    )
    db.add_all([next_question, next_answer, next_evaluation])
    db.commit()

    updated_report = report_service.generate_report(db, session_id, user_id)
    assert updated_report.overall_score == 6.8
    assert updated_report.evaluated_count == 2
    assert call_count == 2


def test_report_includes_skipped_questions_without_scoring_them(report_db, monkeypatch) -> None:
    db, user_id, _, session_id = report_db
    skipped_question = Question(
        session_id=session_id,
        text="A skipped question?",
        topic="Databases",
        difficulty="medium",
        order_index=1,
        expected_key_points=["A point"],
        status="skipped",
    )
    db.add(skipped_question)
    db.commit()
    monkeypatch.setattr(
        report_service.llm_service,
        "generate_json",
        lambda *_args, **_kwargs: _report_content(),
    )

    report = report_service.generate_report(db, session_id, user_id)

    assert report.overall_score == 7.5
    assert report.skipped_count == 1
    assert report.questions[1].status == "skipped"
    assert report.questions[1].evaluation is None


def test_resume_mode_report_requires_resume_insights(report_db, monkeypatch) -> None:
    db, user_id, _, session_id = report_db
    interview = db.get(InterviewSession, session_id)
    question = db.scalar(
        select(Question).where(Question.session_id == session_id)
    )
    assert interview is not None
    assert question is not None
    interview.mode = "resume"
    question.source = "resume"
    db.commit()
    monkeypatch.setattr(
        report_service.llm_service,
        "generate_json",
        lambda *_args, **_kwargs: _report_content(resume=True),
    )

    report = report_service.generate_report(db, session_id, user_id)

    assert report.resume_insights is not None
    assert report.resume_insights.convincingly_explained


def test_unfinished_and_other_users_reports_are_rejected(report_db) -> None:
    db, user_id, other_user_id, session_id = report_db

    with pytest.raises(HTTPException) as incomplete_error:
        report_service.generate_report(db, session_id, other_user_id)
    assert incomplete_error.value.status_code == 404

    incomplete = InterviewSession(
        user_id=user_id,
        role="Backend Developer",
        level="intermediate",
        topics=["APIs"],
        total_questions=1,
        status="in_progress",
    )
    db.add(incomplete)
    db.commit()
    with pytest.raises(HTTPException) as unfinished_error:
        report_service.generate_report(db, incomplete.id, user_id)
    assert unfinished_error.value.status_code == 409


def test_report_endpoints_enforce_completion_and_ownership(
    authenticated_client,
    authenticated_user,
    test_db,
) -> None:
    incomplete = InterviewSession(
        user_id=authenticated_user.id,
        role="Backend Developer",
        level="intermediate",
        topics=["APIs"],
        total_questions=1,
        status="in_progress",
    )
    other_user = User(
        email="private-report@example.test",
        full_name="Private Report",
        hashed_password="unused",
    )
    test_db.add_all([incomplete, other_user])
    test_db.flush()
    private_session = InterviewSession(
        user_id=other_user.id,
        role="Backend Developer",
        level="intermediate",
        topics=["APIs"],
        total_questions=1,
        status="completed",
    )
    test_db.add(private_session)
    test_db.commit()

    incomplete_response = authenticated_client.get(
        f"/api/v1/reports/{incomplete.id}"
    )
    private_response = authenticated_client.get(
        f"/api/v1/reports/{private_session.id}"
    )

    assert incomplete_response.status_code == 409
    assert "completed" in incomplete_response.json()["error"]["message"].lower()
    assert private_response.status_code == 404
