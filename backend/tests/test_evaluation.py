"""Evaluation schema and service behavior tests."""

import pytest
from pydantic import ValidationError

from app.models.answer import Answer
from app.models.interview_session import InterviewSession
from app.models.question import Question
from app.schemas.evaluation import EvaluationOutput
from app.services import evaluation_service
from app.services.evaluation_service import EvaluationError, evaluate_answer
from app.services.llm_service import LLMOutputError


def _answer(
    text: str = (
        "A sufficiently detailed answer explains versioning and error handling "
        "with a concrete example and relevant trade-offs."
    ),
) -> Answer:
    """Build an unsaved answer with the interview context used by the evaluator."""
    interview = InterviewSession(
        role="Backend Developer",
        level="intermediate",
        topics=["APIs"],
        total_questions=1,
    )
    question = Question(
        text="How would you design a reusable API?",
        topic="APIs",
        difficulty="medium",
        order_index=0,
        expected_key_points=["Versioning", "Error contracts"],
        session=interview,
    )
    return Answer(text=text, question=question)


def _evaluation_output(**overrides: object) -> EvaluationOutput:
    """Return a valid evaluator result with optional field overrides."""
    values: dict[str, object] = {
        "correctness": 10,
        "relevance": 8,
        "depth": 6,
        "clarity": 4,
        "confidence": "medium",
        "strengths": ["Identified API versioning."],
        "weaknesses": ["Did not explain error contracts."],
        "missing_points": ["Error contracts"],
        "feedback": "The answer covered versioning but omitted error behavior.",
        "improved_answer_example": (
            "I would version the API routes. "
            "I would preserve compatibility for existing clients. "
            "I would define consistent error responses. "
            "I would test these contracts during each release."
        ),
    }
    values.update(overrides)
    return EvaluationOutput.model_validate(values)


@pytest.mark.parametrize("score", [-1, 11])
def test_evaluation_output_rejects_scores_out_of_bounds(score: int) -> None:
    """Each rubric dimension rejects values outside the 0-10 scale."""
    with pytest.raises(ValidationError, match="between 0 and 10"):
        _evaluation_output(correctness=score)


def test_evaluation_output_rejects_blank_feedback_and_non_list_evidence() -> None:
    """Feedback must be non-empty and evidence fields must be lists."""
    with pytest.raises(ValidationError):
        _evaluation_output(feedback="  ")
    with pytest.raises(ValidationError):
        _evaluation_output(strengths="not a list")


def test_bad_llm_output_is_reported_without_creating_evaluation(monkeypatch) -> None:
    """Invalid model output raises a clear error instead of returning partial data."""
    def raise_bad_json(prompt, schema, **kwargs):
        raise LLMOutputError("invalid JSON")

    monkeypatch.setattr(
        evaluation_service.llm_service,
        "generate_json",
        raise_bad_json,
    )

    with pytest.raises(EvaluationError, match="evaluation failed"):
        evaluate_answer(_answer())


@pytest.mark.parametrize("text", [" ", "Um, I think it works like this."])
def test_short_answer_uses_deterministic_low_score_without_llm(
    monkeypatch,
    text: str,
) -> None:
    """Empty and under-ten-meaningful-word answers bypass Gemini."""
    monkeypatch.setattr(
        evaluation_service.llm_service,
        "generate_json",
        lambda *args, **kwargs: pytest.fail("The LLM must not be called"),
    )

    evaluation = evaluate_answer(_answer(text))

    assert evaluation.correctness == 0
    assert evaluation.relevance == 0
    assert evaluation.depth == 0
    assert evaluation.overall_score < 1
    assert evaluation.missing_points == ["Versioning", "Error contracts"]
    assert evaluation.confidence == "high"
    assert "too short" in evaluation.feedback.casefold()
    assert evaluation.followup_recommended is False


def test_overall_score_uses_weighted_rubric_in_code(monkeypatch) -> None:
    """The persisted overall score is the configured weighted dimension average."""
    monkeypatch.setattr(
        evaluation_service.llm_service,
        "generate_json",
        lambda prompt, schema, **kwargs: _evaluation_output(),
    )

    evaluation = evaluate_answer(_answer())

    assert evaluation.overall_score == 7.8
