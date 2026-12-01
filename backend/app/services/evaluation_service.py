"""Schema-validated answer evaluation and deterministic score calculation."""

import json
import logging
import re

from google.api_core import exceptions as google_api_exceptions
from pydantic import ValidationError

from app.core.config import get_settings
from app.models.answer import Answer
from app.models.evaluation import Evaluation
from app.schemas.evaluation import EvaluationOutput
from app.services.llm_service import LLMOutputError, llm_service
from app.services.prompts import EVALUATION, PROMPT_VERSION

logger = logging.getLogger(__name__)
_WORD_PATTERN = re.compile(r"[^\W_]+(?:['’-][^\W_]+)*", re.UNICODE)
_FILLER_WORDS = {"um", "uh", "erm", "hmm", "like"}


def _meaningful_word_count(text: str) -> int:
    return sum(
        word.casefold() not in _FILLER_WORDS
        for word in _WORD_PATTERN.findall(text)
    )


def _weighted_overall_score(
    correctness: float,
    relevance: float,
    depth: float,
    clarity: float,
) -> float:
    return round(
        correctness * 0.40
        + relevance * 0.25
        + depth * 0.20
        + clarity * 0.15,
        1,
    )


class EvaluationError(RuntimeError):
    """Raised when an answer could not be evaluated safely."""


def evaluate_answer(answer: Answer) -> Evaluation:
    """Evaluate an answer and return an unsaved evaluation ORM object."""
    question = answer.question
    expected_points = question.expected_key_points or []
    answer_text = answer.text.strip()

    if _meaningful_word_count(answer_text) < 10:
        correctness = 0.0
        relevance = 0.0
        depth = 0.0
        clarity = 1.0 if answer_text else 0.0
        return Evaluation(
            answer=answer,
            correctness=correctness,
            relevance=relevance,
            depth=depth,
            clarity=clarity,
            overall_score=_weighted_overall_score(
                correctness,
                relevance,
                depth,
                clarity,
            ),
            strengths=[],
            weaknesses=["The response is too short to demonstrate the required knowledge."],
            missing_points=list(expected_points),
            confidence="high",
            feedback="Answer too short to evaluate reliably. Please add more detail.",
            improved_answer_example=(
                "I would begin by answering the question directly. "
                "Then I would explain the main technical reasoning. "
                "I would connect that reasoning to the expected key points. "
                "Finally, I would give a concrete example and mention an important trade-off."
            ),
            followup_recommended=False,
            prompt_version=PROMPT_VERSION,
        )

    session = question.session
    prompt = EVALUATION.format(
        role=session.role,
        level=session.level,
        session_mode=session.mode,
        source=question.source,
        question=question.text,
        topic=question.topic,
        expected_key_points=json.dumps(expected_points, ensure_ascii=True),
        candidate_answer=answer_text,
    )
    try:
        generated = llm_service.generate_json(
            prompt,
            EvaluationOutput,
            temperature=0.1,
            suppress_sensitive_logs=True,
            model_name=(
                get_settings().GEMINI_MODEL_EVAL
                or get_settings().GEMINI_MODEL
            ),
        )
        output = EvaluationOutput.model_validate(generated)
    except (
        LLMOutputError,
        ValidationError,
        TypeError,
        ValueError,
        google_api_exceptions.GoogleAPICallError,
        TimeoutError,
        ConnectionError,
        RuntimeError,
    ) as exc:
        logger.warning(
            "Answer evaluation failed (cause=%s); answer content omitted",
            type(exc).__name__,
        )
        raise EvaluationError(
            "Answer evaluation failed. Retry evaluation."
        ) from exc

    overall_score = _weighted_overall_score(
        output.correctness,
        output.relevance,
        output.depth,
        output.clarity,
    )
    return Evaluation(
        answer=answer,
        correctness=output.correctness,
        relevance=output.relevance,
        depth=output.depth,
        clarity=output.clarity,
        confidence=output.confidence,
        overall_score=overall_score,
        strengths=output.strengths,
        weaknesses=output.weaknesses,
        missing_points=output.missing_points,
        feedback=output.feedback,
        improved_answer_example=output.improved_answer_example,
        followup_recommended=False,
        prompt_version=PROMPT_VERSION,
    )
