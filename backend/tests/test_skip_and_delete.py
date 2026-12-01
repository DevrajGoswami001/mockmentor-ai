"""Question skipping, progress, report, and session deletion tests."""

from fastapi import status
from sqlalchemy import func, select

from app.core.security import create_access_token
from app.models.answer import Answer
from app.models.evaluation import Evaluation
from app.models.interview_session import InterviewSession
from app.models.question import Question
from app.models.user import User
from app.schemas.evaluation import FollowUpDecision
from scripts.seed_roles import seed_roles


def _create_started_session(client, test_db, total_questions: int = 2) -> int:
    seed_roles(test_db)
    created = client.post(
        "/api/v1/interviews",
        json={
            "role": "python-backend-developer",
            "level": "intermediate",
            "topics": ["APIs", "Databases"],
            "total_questions": total_questions,
        },
    )
    assert created.status_code == status.HTTP_201_CREATED
    session_id = created.json()["id"]

    started = client.post(f"/api/v1/interviews/{session_id}/start")
    assert started.status_code == status.HTTP_200_OK
    return session_id


def test_skip_updates_progress_and_report_without_scoring(
    authenticated_client,
    test_db,
    mock_llm,
) -> None:
    session_id = _create_started_session(authenticated_client, test_db)

    first_question = authenticated_client.get(
        f"/api/v1/interviews/{session_id}/next-question"
    ).json()
    initial_progress = authenticated_client.get(
        f"/api/v1/interviews/{session_id}/progress"
    )
    assert initial_progress.json() == {
        "answered_count": 0,
        "skipped_count": 0,
        "completed_count": 0,
        "total": 2,
    }

    skipped = authenticated_client.post(
        f"/api/v1/interviews/{session_id}/questions/{first_question['id']}/skip"
    )
    assert skipped.status_code == status.HTTP_200_OK
    assert skipped.json() == {
        "answered_count": 0,
        "skipped_count": 1,
        "completed_count": 1,
        "total": 2,
    }
    assert mock_llm.call_count == 1

    assert test_db.scalar(
        select(Answer.id).where(Answer.question_id == first_question["id"])
    ) is None

    skipped_again = authenticated_client.post(
        f"/api/v1/interviews/{session_id}/questions/{first_question['id']}/skip"
    )
    assert skipped_again.status_code == status.HTTP_409_CONFLICT
    answer_after_skip = authenticated_client.post(
        f"/api/v1/interviews/{session_id}/questions/{first_question['id']}/answer",
        json={"text": "I would answer the skipped question.", "time_taken_seconds": 1},
    )
    assert answer_after_skip.status_code == status.HTTP_409_CONFLICT

    second_question = authenticated_client.get(
        f"/api/v1/interviews/{session_id}/next-question"
    ).json()
    assert second_question["id"] != first_question["id"]
    assert second_question["status"] == "pending"

    answered = authenticated_client.post(
        f"/api/v1/interviews/{session_id}/questions/{second_question['id']}/answer",
        json={
            "text": (
                "I would use a carefully indexed database table and measure "
                "query plans under realistic traffic."
            ),
            "time_taken_seconds": 18,
        },
    )
    assert answered.status_code == status.HTTP_201_CREATED
    assert answered.json()["progress"]["answered_count"] == 1
    assert answered.json()["progress"]["skipped_count"] == 1
    assert answered.json()["progress"]["completed_count"] == 2
    assert answered.json()["progress"]["total"] == 2
    assert authenticated_client.get(
        f"/api/v1/interviews/{session_id}/next-question"
    ).json() is None

    ended = authenticated_client.post(f"/api/v1/interviews/{session_id}/end")
    assert ended.status_code == status.HTTP_200_OK
    assert ended.json()["overall_score"] == 7.0
    report = authenticated_client.get(f"/api/v1/reports/{session_id}")
    assert report.status_code == status.HTTP_200_OK
    assert report.json()["overall_score"] == 7.0
    assert report.json()["created_at"].endswith("Z")
    skipped_report_question = next(
        item
        for item in report.json()["questions"]
        if item["question_id"] == first_question["id"]
    )
    assert skipped_report_question["status"] == "skipped"
    assert skipped_report_question["answer_text"] is None
    assert skipped_report_question["evaluation"] is None
    answered_report_question = next(
        item
        for item in report.json()["questions"]
        if item["question_id"] == second_question["id"]
    )
    assert answered_report_question["status"] == "answered"


def test_skip_rejects_another_users_session(
    authenticated_client,
    authenticated_user,
    test_db,
    mock_llm,
) -> None:
    session_id = _create_started_session(authenticated_client, test_db, 1)
    question = authenticated_client.get(
        f"/api/v1/interviews/{session_id}/next-question"
    ).json()

    other_user = User(
        email="skip-other@example.test",
        full_name="Other User",
        hashed_password="unused",
    )
    test_db.add(other_user)
    test_db.commit()
    other_headers = {
        "Authorization": f"Bearer {create_access_token(str(other_user.id))}"
    }

    response = authenticated_client.post(
        f"/api/v1/interviews/{session_id}/questions/{question['id']}/skip",
        headers=other_headers,
    )
    assert response.status_code == status.HTTP_404_NOT_FOUND
    assert authenticated_user.id != other_user.id


def _enable_one_followup(mock_llm) -> None:
    original_generate = mock_llm.side_effect
    decisions = 0

    def generate_with_followup(prompt, schema, **kwargs):
        nonlocal decisions
        if schema is FollowUpDecision:
            decisions += 1
            if decisions == 1:
                return FollowUpDecision(
                    should_followup=True,
                    reason="Ask for a concrete compatibility strategy.",
                    followup_question="How would you preserve compatibility for older clients?",
                    target_topic="APIs",
                )
        return original_generate(prompt, schema, **kwargs)

    mock_llm.side_effect = generate_with_followup


def test_followup_answer_is_evaluated_once_then_regular_order_and_report_work(
    authenticated_client,
    test_db,
    mock_llm,
) -> None:
    _enable_one_followup(mock_llm)
    session_id = _create_started_session(authenticated_client, test_db)
    original = authenticated_client.get(
        f"/api/v1/interviews/{session_id}/next-question"
    ).json()

    original_answer = authenticated_client.post(
        f"/api/v1/interviews/{session_id}/questions/{original['id']}/answer",
        json={
            "text": (
                "I would version the API, document compatibility guarantees, "
                "monitor client usage, and test upgrades before release."
            ),
            "time_taken_seconds": 24,
        },
    )
    assert original_answer.status_code == status.HTTP_201_CREATED
    assert original_answer.json()["followup_question"]["is_followup"] is True
    assert original_answer.json()["progress"]["completed_count"] == 1

    followup = authenticated_client.get(
        f"/api/v1/interviews/{session_id}/next-question"
    ).json()
    assert followup["is_followup"] is True
    assert followup["parent_question_id"] == original["id"]
    followup_answer = authenticated_client.post(
        f"/api/v1/interviews/{session_id}/questions/{followup['id']}/answer",
        json={
            "text": (
                "I would keep old routes supported, publish a migration plan, "
                "monitor adoption, and remove old versions only after notice."
            ),
            "time_taken_seconds": 31,
            "input_type": "voice",
        },
    )
    assert followup_answer.status_code == status.HTTP_201_CREATED
    assert followup_answer.json()["evaluation"] is not None
    assert followup_answer.json()["followup_question"] is None
    assert followup_answer.json()["answer"]["input_type"] == "voice"
    assert followup_answer.json()["progress"] == {
        "answered_count": 1,
        "skipped_count": 0,
        "completed_count": 1,
        "total": 2,
    }

    regular = authenticated_client.get(
        f"/api/v1/interviews/{session_id}/next-question"
    ).json()
    assert regular["is_followup"] is False
    assert regular["id"] != original["id"]
    regular_answer = authenticated_client.post(
        f"/api/v1/interviews/{session_id}/questions/{regular['id']}/answer",
        json={
            "text": (
                "I would define a stable API contract, validate inputs, "
                "measure production behavior, and document operational trade-offs."
            ),
            "time_taken_seconds": 28,
        },
    )
    assert regular_answer.status_code == status.HTTP_201_CREATED
    assert authenticated_client.get(
        f"/api/v1/interviews/{session_id}/next-question"
    ).json() is None
    assert authenticated_client.post(
        f"/api/v1/interviews/{session_id}/end"
    ).status_code == status.HTTP_200_OK

    report = authenticated_client.get(f"/api/v1/reports/{session_id}")
    assert report.status_code == status.HTTP_200_OK
    assert sum(item["is_followup"] for item in report.json()["questions"]) == 1
    assert len(report.json()["questions"]) == 3


def test_skipping_followup_advances_without_scoring_it(
    authenticated_client,
    test_db,
    mock_llm,
) -> None:
    _enable_one_followup(mock_llm)
    session_id = _create_started_session(authenticated_client, test_db)
    original = authenticated_client.get(
        f"/api/v1/interviews/{session_id}/next-question"
    ).json()
    original_answer = authenticated_client.post(
        f"/api/v1/interviews/{session_id}/questions/{original['id']}/answer",
        json={
            "text": (
                "I would version the API, document compatibility guarantees, "
                "monitor client usage, and test upgrades before release."
            ),
            "time_taken_seconds": 20,
        },
    )
    followup_id = original_answer.json()["followup_question"]["id"]
    followup = authenticated_client.get(
        f"/api/v1/interviews/{session_id}/next-question"
    ).json()
    skipped = authenticated_client.post(
        f"/api/v1/interviews/{session_id}/questions/{followup['id']}/skip"
    )

    assert followup["id"] == followup_id
    assert skipped.status_code == status.HTTP_200_OK
    assert skipped.json() == {
        "answered_count": 1,
        "skipped_count": 0,
        "completed_count": 1,
        "total": 2,
    }
    assert test_db.scalar(
        select(Answer.id).where(Answer.question_id == followup_id)
    ) is None
    regular = authenticated_client.get(
        f"/api/v1/interviews/{session_id}/next-question"
    ).json()
    assert regular["is_followup"] is False


def test_delete_session_is_user_scoped_and_removes_related_data(
    authenticated_client,
    authenticated_user,
    test_db,
) -> None:
    other_user = User(
        email="delete-other@example.test",
        full_name="Other User",
        hashed_password="unused",
    )
    test_db.add(other_user)
    test_db.flush()
    interview = InterviewSession(
        user_id=authenticated_user.id,
        role="Backend Developer",
        level="intermediate",
        topics=["APIs"],
        total_questions=1,
        status="completed",
    )
    test_db.add(interview)
    test_db.flush()
    question = Question(
        session=interview,
        text="How would you design a reusable API?",
        topic="APIs",
        difficulty="medium",
        order_index=0,
        status="answered",
        expected_key_points=["Versioning"],
    )
    answer = Answer(
        question=question,
        session_id=interview.id,
        user_id=authenticated_user.id,
        text="I would version the API and explain the compatibility trade-offs.",
        input_type="text",
        time_taken_seconds=20,
    )
    evaluation = Evaluation(
        answer=answer,
        correctness=7,
        relevance=7,
        depth=6,
        clarity=8,
        overall_score=7,
        strengths=["Explained versioning."],
        weaknesses=[],
        missing_points=[],
        feedback="A relevant answer.",
        confidence="medium",
        improved_answer_example=(
            "I would version the endpoints carefully. "
            "I would preserve compatibility for existing clients. "
            "I would document the migration path. "
            "I would verify compatibility with automated tests."
        ),
        prompt_version="1.0",
    )
    test_db.add_all([question, answer, evaluation])
    test_db.commit()
    session_id = interview.id
    question_id = question.id
    answer_id = answer.id
    evaluation_id = evaluation.id

    other_headers = {
        "Authorization": f"Bearer {create_access_token(str(other_user.id))}"
    }
    foreign_delete = authenticated_client.delete(
        f"/api/v1/interviews/{session_id}",
        headers=other_headers,
    )
    assert foreign_delete.status_code == status.HTTP_404_NOT_FOUND

    deleted = authenticated_client.delete(f"/api/v1/interviews/{session_id}")
    assert deleted.status_code == status.HTTP_204_NO_CONTENT
    assert test_db.scalar(
        select(func.count(InterviewSession.id)).where(
            InterviewSession.id == session_id
        )
    ) == 0
    assert test_db.scalar(
        select(func.count(Question.id)).where(Question.id == question_id)
    ) == 0
    assert test_db.scalar(
        select(func.count(Answer.id)).where(Answer.id == answer_id)
    ) == 0
    assert test_db.scalar(
        select(func.count(Evaluation.id)).where(Evaluation.id == evaluation_id)
    ) == 0
