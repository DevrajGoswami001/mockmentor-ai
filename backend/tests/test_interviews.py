"""Interview API tests using an isolated SQLite database."""

import os
from collections.abc import Generator
from datetime import datetime

from google.api_core.exceptions import NotFound
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

os.environ.setdefault("DATABASE_URL", "sqlite://")

from app.api.deps import get_db
from app.api.v1 import transcribe as transcribe_api
from app.core.config import get_settings
from app.core.security import create_access_token
from app.db.base import Base
from app.main import app
from app.models.answer import Answer
from app.models.evaluation import Evaluation
from app.models.interview_session import InterviewSession
from app.models.question import Question
from app.models.resume import Resume
from app.models.topic_stat import TopicStat
from app.models.user import User
from app.schemas.evaluation import EvaluationOutput, FollowUpDecision
from app.schemas.question import GeneratedQuestion, QuestionGenerationOutput
from app.services import question_service
from app.utils.file_utils import create_user_audio_path, relative_audio_path
from scripts.seed_roles import seed_roles


def test_interview_api_timestamps_include_utc_marker(
    authenticated_client,
    test_db,
) -> None:
    """Naive timestamps read from SQLite are serialized as explicit UTC."""
    seed_roles(test_db)
    created = authenticated_client.post(
        "/api/v1/interviews",
        json={
            "role": "python-backend-developer",
            "level": "intermediate",
            "topics": ["APIs"],
            "total_questions": 1,
        },
    )
    assert created.status_code == 201
    assert created.json()["created_at"].endswith("Z")

    interview = test_db.get(InterviewSession, created.json()["id"])
    assert interview is not None
    interview.created_at = datetime(2024, 12, 1, 20, 0)
    test_db.commit()

    response = authenticated_client.get(
        f"/api/v1/interviews/{interview.id}"
    )
    assert response.status_code == 200
    assert response.json()["created_at"] == "2024-12-01T20:00:00Z"


def test_resume_mode_requires_an_owned_usable_resume() -> None:
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    test_session = sessionmaker(bind=engine, class_=Session)
    with test_session() as db:
        seed_roles(db)
        first_user = User(
            email="resume-mode-first@example.test",
            full_name="First User",
            hashed_password="unused",
        )
        second_user = User(
            email="resume-mode-second@example.test",
            full_name="Second User",
            hashed_password="unused",
        )
        db.add_all([first_user, second_user])
        db.commit()
        db.refresh(first_user)
        db.refresh(second_user)
        foreign_resume = Resume(
            user_id=second_user.id,
            original_filename="foreign.pdf",
            file_path="not-used",
            extracted_text="private",
            parsed_profile={
                "name": "Second User",
                "summary": "",
                "skills": ["Python"],
                "projects": [],
                "experience": [],
                "education": [],
            },
        )
        own_resume = Resume(
            user_id=first_user.id,
            original_filename="own.pdf",
            file_path="not-used",
            extracted_text="private",
            parsed_profile={
                "name": "First User",
                "summary": "",
                "skills": ["Python"],
                "projects": [],
                "experience": [],
                "education": [],
            },
        )
        unparsed_resume = Resume(
            user_id=first_user.id,
            original_filename="unparsed.pdf",
            file_path="not-used",
            extracted_text="private",
            parsed_profile=None,
        )
        db.add_all([foreign_resume, own_resume, unparsed_resume])
        db.commit()
        db.refresh(foreign_resume)
        db.refresh(own_resume)
        db.refresh(unparsed_resume)
        token = create_access_token(str(first_user.id))

    def override_get_db() -> Generator[Session, None, None]:
        with test_session() as db:
            yield db

    app.dependency_overrides[get_db] = override_get_db
    try:
        with TestClient(app) as client:
            headers = {"Authorization": f"Bearer {token}"}
            base_request = {
                "role": "python-backend-developer",
                "level": "intermediate",
                "mode": "resume",
                "total_questions": 2,
            }

            missing_resume = client.post(
                "/api/v1/interviews",
                headers=headers,
                json=base_request,
            )
            assert missing_resume.status_code == 422

            foreign_resume_response = client.post(
                "/api/v1/interviews",
                headers=headers,
                json={**base_request, "resume_id": foreign_resume.id},
            )
            assert foreign_resume_response.status_code == 404

            unusable_resume = client.post(
                "/api/v1/interviews",
                headers=headers,
                json={**base_request, "resume_id": unparsed_resume.id},
            )
            assert unusable_resume.status_code == 422
            assert "parsed profile" in unusable_resume.json()["error"]["message"]

            created = client.post(
                "/api/v1/interviews",
                headers=headers,
                json={**base_request, "resume_id": own_resume.id},
            )
            assert created.status_code == 201
            assert created.json()["mode"] == "resume"
            assert created.json()["topics"] == []
            assert created.json()["resume_question_ratio"] == 100
            assert created.json()["resume_summary"] == {
                "resume_id": own_resume.id,
                "original_filename": "own.pdf",
                "candidate_name": "First User",
                "top_skills": ["Python"],
                "top_projects": [],
            }
            assert "private" not in created.text
    finally:
        app.dependency_overrides.pop(get_db, None)
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_interview_flow_is_user_scoped_and_hides_key_points(
    monkeypatch,
    tmp_path,
    caplog,
) -> None:
    """Users can start interviews and submit both text and transcribed voice answers."""
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    test_session = sessionmaker(bind=engine, class_=Session)
    with test_session() as db:
        seed_roles(db)
        first_user = User(
            email="first@example.test",
            full_name="First User",
            hashed_password="unused",
        )
        second_user = User(
            email="second@example.test",
            full_name="Second User",
            hashed_password="unused",
        )
        db.add_all([first_user, second_user])
        db.commit()
        db.refresh(first_user)
        db.refresh(second_user)
        first_token = create_access_token(str(first_user.id))
        second_token = create_access_token(str(second_user.id))

    def override_get_db() -> Generator[Session, None, None]:
        with test_session() as db:
            yield db

    generated = QuestionGenerationOutput(
        questions=[
            GeneratedQuestion(
                text="How would you design a reusable API?",
                topic="APIs",
                difficulty="medium",
                expected_key_points=["Versioning", "Error contracts"],
            ),
            GeneratedQuestion(
                text="How do database transactions protect updates?",
                topic="Databases",
                difficulty="medium",
                expected_key_points=["Atomicity", "Rollback"],
            ),
        ]
    )

    def mock_generate_json(prompt, schema, **kwargs):
        if schema is QuestionGenerationOutput:
            return generated
        if schema is EvaluationOutput:
            return EvaluationOutput(
                correctness=7,
                relevance=7,
                depth=6,
                clarity=8,
                confidence="medium",
                strengths=["Mentioned versioned contracts."],
                weaknesses=["Could add trade-offs."],
                missing_points=["Error contracts"],
                feedback="The answer is relevant but needs more detail.",
                improved_answer_example=(
                    "I would version the API endpoints. "
                    "I would keep existing clients compatible. "
                    "I would define a consistent error format. "
                    "I would test the behavior across supported versions."
                ),
            )
        return FollowUpDecision(
            should_followup=False,
            reason="The answer provides enough information for this question.",
            followup_question=None,
            target_topic="APIs",
        )

    monkeypatch.setattr(
        question_service.llm_service,
        "generate_json",
        mock_generate_json,
    )

    app.dependency_overrides[get_db] = override_get_db
    try:
        with TestClient(app) as client:
            assert client.post("/api/v1/interviews").status_code == 401

            first_headers = {"Authorization": f"Bearer {first_token}"}
            second_headers = {"Authorization": f"Bearer {second_token}"}
            created = client.post(
                "/api/v1/interviews",
                headers=first_headers,
                json={
                    "role": "python-backend-developer",
                    "level": "intermediate",
                    "topics": ["APIs", "Databases"],
                    "total_questions": 2,
                },
            )
            assert created.status_code == 201
            session_id = created.json()["id"]

            def unavailable_model(prompt, schema, **kwargs):
                raise NotFound("model not found; test-gemini-secret")

            monkeypatch.setattr(
                question_service.llm_service,
                "generate_json",
                unavailable_model,
            )
            failed_start = client.post(
                f"/api/v1/interviews/{session_id}/start",
                headers=first_headers,
            )
            assert failed_start.status_code == 502
            assert failed_start.json()["error"]["message"] == (
                "Question generation failed: The configured Gemini model is unavailable."
            )
            assert "test-gemini-secret" not in caplog.text
            assert "generated_response=" not in caplog.text
            assert "Traceback (most recent call last)" in caplog.text
            assert "NotFound" in caplog.text
            assert (
                client.get(
                    f"/api/v1/interviews/{session_id}",
                    headers=first_headers,
                ).json()["status"]
                == "created"
            )

            monkeypatch.setattr(
                question_service.llm_service,
                "generate_json",
                mock_generate_json,
            )
            started = client.post(
                f"/api/v1/interviews/{session_id}/start",
                headers=first_headers,
            )
            assert started.status_code == 200
            assert started.json()["status"] == "in_progress"
            assert "questions" not in started.json()
            assert "expected_key_points" not in started.text

            first_question = client.get(
                f"/api/v1/interviews/{session_id}/next-question",
                headers=first_headers,
            )
            with test_session() as db:
                parent = db.scalar(
                    select(Question).where(
                        Question.session_id == session_id,
                        Question.order_index == 0,
                    )
                )
                assert parent is not None
                db.add(
                    Question(
                        session_id=session_id,
                        text="What API versioning trade-offs would you consider?",
                        topic="APIs",
                        difficulty="medium",
                        order_index=0,
                        is_followup=True,
                        parent_question_id=parent.id,
                        expected_key_points=["Compatibility"],
                    )
                )
                db.commit()
            second_question = client.get(
                f"/api/v1/interviews/{session_id}/next-question",
                headers=first_headers,
            )
            third_question = client.get(
                f"/api/v1/interviews/{session_id}/next-question",
                headers=first_headers,
            )
            no_more_questions = client.get(
                f"/api/v1/interviews/{session_id}/next-question",
                headers=first_headers,
            )
            assert first_question.status_code == 200
            assert first_question.json()["topic"] == "APIs"
            assert "expected_key_points" not in first_question.json()
            assert second_question.json()["is_followup"] is True
            assert second_question.json()["parent_question_id"] == first_question.json()["id"]
            assert third_question.json()["topic"] == "Databases"
            assert no_more_questions.json() is None

            answer_url = (
                f"/api/v1/interviews/{session_id}/questions/"
                f"{first_question.json()['id']}/answer"
            )
            saved_answer = client.post(
                answer_url,
                headers=first_headers,
                json={
                    "text": (
                        "  I would use versioned contracts and document compatibility "
                        "rules for older clients.  "
                    ),
                    "time_taken_seconds": 37,
                },
            )
            assert saved_answer.status_code == 201
            assert saved_answer.json()["answer"]["text"] == (
                "I would use versioned contracts and document compatibility "
                "rules for older clients."
            )
            assert saved_answer.json()["answer"]["input_type"] == "text"
            assert saved_answer.json()["progress"]["answered_count"] == 1
            assert saved_answer.json()["progress"]["total"] == 2
            assert saved_answer.json()["evaluation"]["overall_score"] == 7.0
            assert saved_answer.json()["followup_question"] is None
            with test_session() as db:
                stored_answer = db.scalar(
                    select(Answer).where(
                        Answer.question_id == first_question.json()["id"]
                    )
                )
                assert stored_answer is not None
                assert stored_answer.time_taken_seconds == 37
                stored_evaluation = db.scalar(
                    select(Evaluation).where(
                        Evaluation.answer_id == stored_answer.id
                    )
                )
                assert stored_evaluation is not None
                assert stored_evaluation.followup_recommended is False
                topic_stat = db.scalar(
                    select(TopicStat).where(
                        TopicStat.user_id == first_user.id,
                        TopicStat.topic == "APIs",
                    )
                )
                assert topic_stat is not None
                assert topic_stat.attempts == 1
                assert topic_stat.average_score == 7.0

            duplicate_answer = client.post(
                answer_url,
                headers=first_headers,
                json={"text": "A second attempt", "time_taken_seconds": 12},
            )
            assert duplicate_answer.status_code == 409
            empty_answer = client.post(
                f"/api/v1/interviews/{session_id}/questions/"
                f"{third_question.json()['id']}/answer",
                headers=first_headers,
                json={"text": "  ", "time_taken_seconds": 1},
            )
            assert empty_answer.status_code == 422

            monkeypatch.setattr(
                question_service.llm_service,
                "generate_json",
                mock_generate_json,
            )
            monkeypatch.setattr(
                get_settings(),
                "AUDIO_DIR",
                str(tmp_path / "audio"),
            )
            saved_audio = create_user_audio_path(first_user.id, "webm")
            saved_audio.write_bytes(b"mock audio")
            stored_audio_path = relative_audio_path(saved_audio)

            async def mock_transcribe_upload(upload, user_id, hint_terms):
                assert user_id == first_user.id
                assert hint_terms
                return {
                    "text": "My reviewed voice answer.",
                    "language": "en",
                    "duration": 2.5,
                    "audio_path": stored_audio_path,
                }

            monkeypatch.setattr(
                transcribe_api,
                "transcribe_upload",
                mock_transcribe_upload,
            )
            transcribed = client.post(
                "/api/v1/transcribe",
                headers=first_headers,
                data={
                    "session_id": str(session_id),
                    "question_id": str(third_question.json()["id"]),
                },
                files={"audio": ("answer.webm", b"mock audio", "audio/webm")},
            )
            assert transcribed.status_code == 200
            assert transcribed.json()["transcript"] == "My reviewed voice answer."
            with test_session() as db:
                assert db.scalar(
                    select(Answer).where(
                        Answer.question_id == third_question.json()["id"]
                    )
                ) is None

            voice_answer = client.post(
                f"/api/v1/interviews/{session_id}/questions/"
                f"{third_question.json()['id']}/answer",
                headers=first_headers,
                json={
                    "text": (
                        "My edited voice answer explains the API design, "
                        "compatibility decisions, and trade-offs for clients."
                    ),
                    "time_taken_seconds": 19,
                    "input_type": "voice",
                    "audio_path": stored_audio_path,
                },
            )
            assert voice_answer.status_code == 201
            assert voice_answer.json()["answer"]["input_type"] == "voice"
            assert voice_answer.json()["answer"]["transcript"] == (
                "My edited voice answer explains the API design, "
                "compatibility decisions, and trade-offs for clients."
            )
            assert voice_answer.json()["answer"]["audio_path"] == stored_audio_path
            assert voice_answer.json()["evaluation"]["overall_score"] == 7.0
            with test_session() as db:
                persisted_voice_answer = db.scalar(
                    select(Answer).where(
                        Answer.question_id == third_question.json()["id"]
                    )
                )
                assert persisted_voice_answer is not None
                assert persisted_voice_answer.audio_path == stored_audio_path

            foreign_answer = client.post(
                answer_url,
                headers=second_headers,
                json={"text": "Not mine", "time_taken_seconds": 1},
            )
            assert foreign_answer.status_code == 404
            missing_question = client.post(
                f"/api/v1/interviews/{session_id}/questions/999999/answer",
                headers=first_headers,
                json={"text": "Unknown question", "time_taken_seconds": 1},
            )
            assert missing_question.status_code == 404
            ended = client.post(
                f"/api/v1/interviews/{session_id}/end",
                headers=first_headers,
            )
            assert ended.status_code == 200
            answer_after_end = client.post(
                f"/api/v1/interviews/{session_id}/questions/"
                f"{third_question.json()['id']}/answer",
                headers=first_headers,
                json={"text": "Too late", "time_taken_seconds": 1},
            )
            assert answer_after_end.status_code == 409

            assert client.get(
                "/api/v1/interviews",
                headers=second_headers,
            ).json() == []
            assert client.get(
                f"/api/v1/interviews/{session_id}",
                headers=second_headers,
            ).status_code == 404
    finally:
        app.dependency_overrides.pop(get_db, None)
        Base.metadata.drop_all(bind=engine)
        engine.dispose()
