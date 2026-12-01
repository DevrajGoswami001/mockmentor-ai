"""Persistence and retry behavior for failed answer evaluations."""

from sqlalchemy import select

from app.models.answer import Answer
from app.models.evaluation import Evaluation
from app.models.question import Question
from app.services import answer_service
from app.services.evaluation_service import EvaluationError
from scripts.seed_roles import seed_roles


def test_saved_answer_can_retry_a_failed_evaluation(
    authenticated_client,
    test_db,
    mock_llm,
    monkeypatch,
) -> None:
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
    session_id = created.json()["id"]
    assert authenticated_client.post(
        f"/api/v1/interviews/{session_id}/start"
    ).status_code == 200
    question_response = authenticated_client.get(
        f"/api/v1/interviews/{session_id}/next-question"
    )
    question_id = question_response.json()["id"]

    original_evaluate_answer = answer_service.evaluate_answer
    evaluation_attempts = 0

    def fail_once(answer):
        nonlocal evaluation_attempts
        evaluation_attempts += 1
        if evaluation_attempts == 1:
            raise EvaluationError("temporary evaluation failure")
        return original_evaluate_answer(answer)

    monkeypatch.setattr(answer_service, "evaluate_answer", fail_once)
    submitted = authenticated_client.post(
        f"/api/v1/interviews/{session_id}/questions/{question_id}/answer",
        json={
            "text": (
                "I would version the API, preserve old contracts, and test "
                "compatibility for existing clients."
            ),
            "time_taken_seconds": 25,
        },
    )

    assert submitted.status_code == 201
    submission = submitted.json()
    answer_id = submission["answer"]["id"]
    assert submission["evaluation"] is None
    assert submission["evaluation_error_code"] == "evaluation_failed"
    assert submission["progress"]["answered_count"] == 1
    assert submission["is_last_question"] is True
    assert test_db.scalar(
        select(Answer.id).where(Answer.id == answer_id)
    ) == answer_id
    assert test_db.scalar(
        select(Evaluation.id).where(Evaluation.answer_id == answer_id)
    ) is None
    assert test_db.scalar(
        select(Question.status).where(Question.id == question_id)
    ) == "answered"

    retried = authenticated_client.post(f"/api/v1/answers/{answer_id}/evaluate")

    assert retried.status_code == 200
    assert retried.json()["evaluation_error_code"] is None
    assert retried.json()["evaluation"]["confidence"] == "medium"
    assert retried.json()["evaluation"]["overall_score"] == 7.0
    assert retried.json()["is_last_question"] is True
    assert evaluation_attempts == 2
    assert mock_llm.call_count >= 2
