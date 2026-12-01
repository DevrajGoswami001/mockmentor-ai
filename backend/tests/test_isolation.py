"""Verify that interview endpoints do not reveal another user's session."""

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.interview_session import InterviewSession
from app.models.question import Question
from app.models.user import User


def test_user_cannot_read_answer_end_or_get_foreign_report(
    authenticated_client: TestClient,
    test_db: Session,
    mock_llm,
) -> None:
    """All session reads and writes hide a session owned by a different user."""
    foreign_user = User(
        email="other@example.test",
        full_name="Other User",
        hashed_password="not-used",
    )
    test_db.add(foreign_user)
    test_db.flush()
    foreign_session = InterviewSession(
        user_id=foreign_user.id,
        role="Python Backend Developer",
        level="intermediate",
        topics=["APIs"],
        total_questions=1,
        status="in_progress",
    )
    test_db.add(foreign_session)
    test_db.flush()
    foreign_question = Question(
        session_id=foreign_session.id,
        text="How would you design a stable API?",
        topic="APIs",
        difficulty="medium",
        order_index=0,
        expected_key_points=["Versioning"],
    )
    test_db.add(foreign_question)
    test_db.commit()
    session_id = foreign_session.id
    question_id = foreign_question.id

    read_response = authenticated_client.get(f"/api/v1/interviews/{session_id}")
    next_question_response = authenticated_client.get(
        f"/api/v1/interviews/{session_id}/next-question"
    )
    answer_response = authenticated_client.post(
        f"/api/v1/interviews/{session_id}/questions/{question_id}/answer",
        json={"text": "A complete answer that should never be evaluated.", "time_taken_seconds": 30},
    )
    end_response = authenticated_client.post(
        f"/api/v1/interviews/{session_id}/end"
    )
    report_response = authenticated_client.get(f"/api/v1/reports/{session_id}")

    for response in (
        read_response,
        next_question_response,
        answer_response,
        end_response,
        report_response,
    ):
        assert response.status_code == 404
        assert response.json()["error"]["code"] == "NOT_FOUND"

    assert mock_llm.call_count == 0
    test_db.refresh(foreign_session)
    assert foreign_session.status == "in_progress"
