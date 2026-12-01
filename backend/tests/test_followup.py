"""Dynamic follow-up decision and persistence tests."""

from collections.abc import Generator
from types import SimpleNamespace

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.db.base import Base
from app.models.answer import Answer
from app.models.evaluation import Evaluation
from app.models.interview_session import InterviewSession
from app.models.question import Question
from app.models.user import User
from app.schemas.evaluation import FollowUpDecision
from app.services import followup_service, interview_service


@pytest.fixture
def db_session() -> Generator[Session, None, None]:
    """Provide an isolated in-memory database containing one interview question."""
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    test_session = sessionmaker(bind=engine, class_=Session)
    with test_session() as db:
        user = User(
            email="followup@example.test",
            full_name="Follow-up Test",
            hashed_password="unused",
        )
        db.add(user)
        db.flush()
        interview = InterviewSession(
            user_id=user.id,
            role="Backend Developer",
            level="intermediate",
            topics=["APIs"],
            total_questions=1,
        )
        question = Question(
            session=interview,
            text="How would you design a reusable API?",
            topic="APIs",
            difficulty="medium",
            order_index=0,
            expected_key_points=["Versioning", "Error contracts"],
            presented_at=None,
        )
        db.add_all([user, interview, question])
        db.commit()
        db.refresh(question)
        yield db
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


def _answer_and_evaluation(
    question: Question,
    *,
    overall_score: float = 6.0,
) -> tuple[Answer, Evaluation]:
    """Create unsaved answer and evaluation objects for a persisted question."""
    answer = Answer(
        question=question,
        session_id=question.session_id,
        user_id=question.session.user_id,
        text="I would add versions, but there are trade-offs.",
        input_type="text",
        time_taken_seconds=30,
    )
    evaluation = Evaluation(
        answer=answer,
        correctness=6,
        relevance=6,
        depth=6,
        clarity=6,
        overall_score=overall_score,
        strengths=["Mentioned versioning."],
        weaknesses=["Did not explain compatibility."],
        missing_points=["Error contracts"],
        feedback="The answer is relevant but lacks key details.",
        confidence="medium",
        improved_answer_example=(
            "I would version the endpoints. "
            "I would document the error response format. "
            "I would preserve compatibility for existing clients. "
            "I would verify the behavior with contract tests."
        ),
        prompt_version="1.0",
    )
    return answer, evaluation


def _configure_limits(
    monkeypatch,
    *,
    per_question: int = 1,
    per_session: int = 3,
) -> None:
    """Use deterministic limits without relying on process environment settings."""
    monkeypatch.setattr(
        followup_service,
        "get_settings",
        lambda: SimpleNamespace(
            MAX_FOLLOWUPS_PER_QUESTION=per_question,
            MAX_FOLLOWUPS_PER_SESSION=per_session,
        ),
    )


def _fail_if_llm_called(*_args: object, **_kwargs: object) -> None:
    """Fail clearly when a decision should have been skipped by its limits."""
    pytest.fail(
        "The follow-up decision should have been skipped; "
        f"received {len(_args)} positional and {len(_kwargs)} keyword arguments"
    )


def test_followup_limit_per_original_question_is_respected(
    db_session: Session,
    monkeypatch,
) -> None:
    """A parent that reached its configured cap does not invoke the LLM again."""
    question = db_session.scalar(select(Question))
    assert question is not None
    db_session.add(
        Question(
            session_id=question.session_id,
            text="What backward-compatibility strategy would you use?",
            topic=question.topic,
            difficulty=question.difficulty,
            order_index=question.order_index,
            is_followup=True,
            parent_question_id=question.id,
            expected_key_points=question.expected_key_points,
        )
    )
    db_session.commit()
    answer, evaluation = _answer_and_evaluation(question)
    _configure_limits(monkeypatch, per_question=2)
    monkeypatch.setattr(
        followup_service.llm_service,
        "generate_json",
        _fail_if_llm_called,
    )

    followup = followup_service.decide_followup(
        db_session,
        question,
        answer,
        evaluation,
    )

    assert followup is None


def test_followup_answer_never_triggers_another_followup(
    db_session: Session,
    monkeypatch,
) -> None:
    """A follow-up cannot create a nested follow-up, regardless of remaining limits."""
    parent = db_session.scalar(select(Question))
    assert parent is not None
    followup = Question(
        session_id=parent.session_id,
        text="How would you preserve compatibility for older API clients?",
        topic=parent.topic,
        difficulty=parent.difficulty,
        order_index=parent.order_index,
        is_followup=True,
        parent_question_id=parent.id,
        expected_key_points=parent.expected_key_points,
    )
    db_session.add(followup)
    db_session.flush()
    answer, evaluation = _answer_and_evaluation(followup)
    _configure_limits(monkeypatch, per_question=1, per_session=2)
    monkeypatch.setattr(
        followup_service.llm_service,
        "generate_json",
        _fail_if_llm_called,
    )

    assert followup_service.decide_followup(
        db_session,
        followup,
        answer,
        evaluation,
    ) is None


def test_configured_session_followup_limit_is_respected(
    db_session: Session,
    monkeypatch,
) -> None:
    """The configured session limit can stop follow-ups before the hard cap."""
    question = db_session.scalar(select(Question))
    assert question is not None
    second_question = Question(
        session_id=question.session_id,
        text="How would you monitor API compatibility?",
        topic=question.topic,
        difficulty=question.difficulty,
        order_index=question.order_index + 1,
        expected_key_points=question.expected_key_points,
    )
    db_session.add(
        Question(
            session_id=question.session_id,
            text="How would you preserve compatibility for older API clients?",
            topic=question.topic,
            difficulty=question.difficulty,
            order_index=question.order_index,
            is_followup=True,
            parent_question_id=question.id,
            expected_key_points=question.expected_key_points,
        )
    )
    db_session.add(second_question)
    db_session.commit()
    answer, evaluation = _answer_and_evaluation(second_question)
    _configure_limits(monkeypatch, per_question=1, per_session=1)
    monkeypatch.setattr(
        followup_service.llm_service,
        "generate_json",
        _fail_if_llm_called,
    )

    assert followup_service.decide_followup(
        db_session,
        question,
        answer,
        evaluation,
    ) is None


def test_skipped_question_never_gets_a_followup(
    db_session: Session,
    monkeypatch,
) -> None:
    question = db_session.scalar(select(Question))
    assert question is not None
    question.status = "skipped"
    answer, evaluation = _answer_and_evaluation(question)
    _configure_limits(monkeypatch)
    monkeypatch.setattr(
        followup_service.llm_service,
        "generate_json",
        _fail_if_llm_called,
    )

    assert followup_service.decide_followup(
        db_session,
        question,
        answer,
        evaluation,
    ) is None


def test_global_followup_limit_per_session_is_respected(
    db_session: Session,
    monkeypatch,
) -> None:
    """Follow-ups stop once the configured session-wide budget is used."""
    first_question = db_session.scalar(select(Question))
    assert first_question is not None
    second_question = Question(
        session_id=first_question.session_id,
        text="How would you version a public API?",
        topic=first_question.topic,
        difficulty=first_question.difficulty,
        order_index=1,
        expected_key_points=first_question.expected_key_points,
    )
    db_session.add(second_question)
    db_session.add(
        Question(
            session_id=first_question.session_id,
            text="How do you maintain client compatibility?",
            topic=first_question.topic,
            difficulty=first_question.difficulty,
            order_index=first_question.order_index,
            is_followup=True,
            parent_question_id=first_question.id,
            expected_key_points=first_question.expected_key_points,
        )
    )
    db_session.add(
        Question(
            session_id=first_question.session_id,
            text="How do you monitor breaking API changes?",
            topic=first_question.topic,
            difficulty=first_question.difficulty,
            order_index=first_question.order_index,
            is_followup=True,
            parent_question_id=first_question.id,
            expected_key_points=first_question.expected_key_points,
        )
    )
    db_session.commit()
    answer, evaluation = _answer_and_evaluation(second_question)
    _configure_limits(monkeypatch, per_question=2, per_session=3)
    monkeypatch.setattr(
        followup_service.llm_service,
        "generate_json",
        _fail_if_llm_called,
    )

    followup = followup_service.decide_followup(
        db_session,
        second_question,
        answer,
        evaluation,
    )

    assert followup is None


def test_followup_is_saved_with_original_parent_link(
    db_session: Session,
    monkeypatch,
) -> None:
    """A validated follow-up is staged as a child of the original question."""
    question = db_session.scalar(select(Question))
    assert question is not None
    question.source = "resume"
    answer, evaluation = _answer_and_evaluation(question)
    _configure_limits(monkeypatch)

    def generate_followup(
        _prompt: str,
        _schema: type[FollowUpDecision],
        **_kwargs: object,
    ) -> FollowUpDecision:
        assert _prompt.startswith("Role:")
        assert _schema is FollowUpDecision
        assert _kwargs["temperature"] == 0.1
        return FollowUpDecision(
            should_followup=True,
            reason="Compatibility details were not explained.",
            followup_question="How would you preserve compatibility for old clients?",
            target_topic="APIs",
        )

    monkeypatch.setattr(
        followup_service.llm_service,
        "generate_json",
        generate_followup,
    )

    followup = followup_service.decide_followup(
        db_session,
        question,
        answer,
        evaluation,
    )
    assert followup is not None
    db_session.flush()

    stored = db_session.scalar(
        select(Question).where(Question.id == followup.id)
    )
    assert stored is not None
    assert stored.is_followup is True
    assert stored.source == "resume"
    assert stored.parent_question_id == question.id
    assert evaluation.followup_recommended is True


def test_next_question_returns_followup_before_next_regular_question(
    db_session: Session,
) -> None:
    parent = db_session.scalar(select(Question))
    assert parent is not None
    interview = parent.session
    interview.status = "in_progress"
    parent.status = "answered"
    followup = Question(
        session_id=parent.session_id,
        text="How would you preserve compatibility for old clients?",
        topic=parent.topic,
        difficulty=parent.difficulty,
        order_index=parent.order_index,
        is_followup=True,
        parent_question_id=parent.id,
        expected_key_points=parent.expected_key_points,
        source=parent.source,
    )
    next_regular = Question(
        session_id=parent.session_id,
        text="How would you version a public API?",
        topic=parent.topic,
        difficulty=parent.difficulty,
        order_index=parent.order_index + 1,
        expected_key_points=parent.expected_key_points,
    )
    db_session.add_all([followup, next_regular])
    db_session.commit()
    db_session.refresh(followup)

    next_question = interview_service.get_next_question(
        db_session,
        interview.id,
        interview.user_id,
    )

    assert next_question is not None
    assert next_question.id == followup.id
    followup.status = "answered"
    db_session.commit()

    following_question = interview_service.get_next_question(
        db_session,
        interview.id,
        interview.user_id,
    )

    assert following_question is not None
    assert following_question.id == next_regular.id


def test_skipping_followup_does_not_change_primary_progress(
    db_session: Session,
) -> None:
    parent = db_session.scalar(select(Question))
    assert parent is not None
    interview = parent.session
    interview.status = "in_progress"
    interview.total_questions = 2
    parent.status = "answered"
    followup = Question(
        session_id=parent.session_id,
        text="How would you preserve compatibility for older API clients?",
        topic=parent.topic,
        difficulty=parent.difficulty,
        order_index=parent.order_index,
        is_followup=True,
        parent_question_id=parent.id,
        expected_key_points=parent.expected_key_points,
    )
    regular = Question(
        session_id=parent.session_id,
        text="How would you version a public API?",
        topic=parent.topic,
        difficulty=parent.difficulty,
        order_index=parent.order_index + 1,
        expected_key_points=parent.expected_key_points,
    )
    db_session.add_all([followup, regular])
    db_session.commit()

    progress = interview_service.skip_question(
        db_session,
        interview.id,
        followup.id,
        interview.user_id,
    )

    assert progress.model_dump() == {
        "answered_count": 1,
        "skipped_count": 0,
        "completed_count": 1,
        "total": 2,
    }
    next_question = interview_service.get_next_question(
        db_session,
        interview.id,
        interview.user_id,
    )
    assert next_question is not None
    assert next_question.id == regular.id


def test_excellent_answer_does_not_get_followup(
    db_session: Session,
    monkeypatch,
) -> None:
    """An excellent answer short-circuits follow-up generation."""
    question = db_session.scalar(select(Question))
    assert question is not None
    answer, evaluation = _answer_and_evaluation(question, overall_score=9.5)
    _configure_limits(monkeypatch)

    def fail_if_excellent_calls_llm(*_args: object, **_kwargs: object) -> None:
        """Fail if an excellent answer incorrectly reaches follow-up generation."""
        pytest.fail(
            "Excellent answers need no follow-up; "
            f"received {len(_args)} positional and {len(_kwargs)} keyword arguments"
        )

    monkeypatch.setattr(
        followup_service.llm_service,
        "generate_json",
        fail_if_excellent_calls_llm,
    )

    followup = followup_service.decide_followup(
        db_session,
        question,
        answer,
        evaluation,
    )

    assert followup is None
