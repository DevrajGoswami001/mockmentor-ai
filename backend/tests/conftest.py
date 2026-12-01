"""Shared isolated database, authenticated client, and mock AI fixtures."""

import os
import re
from collections.abc import Generator
from unittest.mock import Mock

os.environ["DATABASE_URL"] = "sqlite://"
os.environ["SECRET_KEY"] = "test-only-signing-key"
os.environ["ENV"] = "dev"
os.environ["AUTH_RATE_LIMIT"] = "5/minute"
os.environ["TRANSCRIBE_RATE_LIMIT"] = "10/minute"
os.environ["ANSWER_RATE_LIMIT"] = "20/minute"
os.environ["MAX_UPLOAD_REQUEST_OVERHEAD_MB"] = "1"
os.environ["GEMINI_API_KEY"] = ""
os.environ["OPENAI_API_KEY"] = ""
os.environ["WHISPER_PROVIDER"] = "api"

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.deps import get_db
from app.core.security import create_access_token
from app.core.rate_limit import limiter
from app.db.base import Base
from app.main import app
from app.models.user import User
from app.schemas.evaluation import EvaluationOutput, FollowUpDecision
from app.schemas.question import GeneratedQuestion, QuestionGenerationOutput
from app.schemas.report import ImprovementDay, ReportContent
from app.schemas.resume import ResumeProfile
from app.services.llm_service import llm_service


@pytest.fixture
def test_engine():
    """Create an in-memory SQLite database isolated to one test."""
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    yield engine
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


@pytest.fixture
def test_session_factory(test_engine):
    """Create sessions that share the test's in-memory database."""
    return sessionmaker(bind=test_engine, class_=Session, expire_on_commit=False)


@pytest.fixture
def test_db(test_session_factory):
    """Provide a direct database session for fixture data setup and assertions."""
    with test_session_factory() as db:
        yield db


@pytest.fixture
def client(test_session_factory) -> Generator[TestClient, None, None]:
    """Provide a test client whose requests use the isolated test database."""
    def override_get_db() -> Generator[Session, None, None]:
        with test_session_factory() as db:
            yield db

    app.dependency_overrides[get_db] = override_get_db
    limiter.reset()
    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.pop(get_db, None)
        limiter.reset()


@pytest.fixture
def authenticated_user(test_db: Session) -> User:
    """Create the default account used by authenticated API tests."""
    user = User(
        email="owner@example.test",
        full_name="Test Owner",
        hashed_password="not-used",
    )
    test_db.add(user)
    test_db.commit()
    test_db.refresh(user)
    return user


@pytest.fixture
def authenticated_client(
    client: TestClient,
    authenticated_user: User,
) -> TestClient:
    """Provide a client authenticated as the default test account."""
    token = create_access_token(str(authenticated_user.id))
    client.headers.update({"Authorization": f"Bearer {token}"})
    return client


@pytest.fixture
def mock_llm(monkeypatch: pytest.MonkeyPatch) -> Mock:
    """Replace Gemini calls with deterministic, Pydantic-validated outputs."""
    def generate_json(prompt: str, schema: type, **_kwargs):
        if schema is QuestionGenerationOutput:
            count_match = re.search(r"Question count: (\d+)", prompt)
            topics_match = re.search(r"Topics: (.+)", prompt)
            count = int(count_match.group(1)) if count_match else 1
            topics = (
                [topic.strip() for topic in topics_match.group(1).split(",")]
                if topics_match
                else ["APIs"]
            )
            return QuestionGenerationOutput(
                questions=[
                    GeneratedQuestion(
                        text=f"How would you approach example {index + 1}?",
                        topic=topics[index % len(topics)],
                        difficulty="medium",
                        expected_key_points=["Explain the reasoning"],
                    )
                    for index in range(count)
                ]
            )
        if schema is EvaluationOutput:
            return EvaluationOutput(
                correctness=7,
                relevance=7,
                depth=6,
                clarity=8,
                confidence="medium",
                strengths=["The answer addresses the question."],
                weaknesses=["Add a concrete example."],
                missing_points=[],
                feedback="The response is relevant and could be more specific.",
                improved_answer_example=(
                    "I would answer the question directly first. "
                    "Then I would describe the main design decision. "
                    "I would explain the trade-offs involved. "
                    "Finally, I would give a concrete example."
                ),
            )
        if schema is FollowUpDecision:
            topic_match = re.search(r"Question topic: (.+)", prompt)
            return FollowUpDecision(
                should_followup=False,
                reason="The answer provides enough information.",
                followup_question=None,
                target_topic=topic_match.group(1).strip() if topic_match else "APIs",
            )
        if schema is ReportContent:
            return ReportContent(
                summary="A useful practice session.",
                overall_assessment="The answers provide a baseline for further practice.",
                top_strengths=[],
                key_weaknesses=["Add specific examples."],
                topic_wise_feedback=[],
                resume_insights=None,
                recommended_topics_to_study=["Practice technical explanations"],
                seven_day_improvement_plan=[
                    ImprovementDay(
                        day=day,
                        focus=f"Practice day {day}",
                        tasks=["Explain one technical concept aloud."],
                    )
                    for day in range(1, 8)
                ],
            )
        if schema is ResumeProfile:
            return ResumeProfile(
                name="Alex Morgan",
                summary="Backend engineer focused on reliable APIs.",
                skills=["Python", "PostgreSQL"],
                projects=[
                    {
                        "name": "Inventory API",
                        "description": "Built an API for stock tracking.",
                        "tech_stack": ["FastAPI", "PostgreSQL"],
                    }
                ],
                experience=[],
                education=[],
            )
        raise AssertionError(f"Unexpected LLM schema: {schema.__name__}")

    mocked_generate = Mock(side_effect=generate_json)
    monkeypatch.setattr(llm_service, "generate_json", mocked_generate)
    return mocked_generate
