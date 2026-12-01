"""Bounded dynamic follow-up decisions and question persistence."""

import json
import logging

from google.api_core import exceptions as google_api_exceptions
from pydantic import ValidationError
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.answer import Answer
from app.models.evaluation import Evaluation
from app.models.question import Question
from app.schemas.evaluation import FollowUpDecision
from app.services.llm_service import LLMOutputError, llm_service
from app.services.prompts import FOLLOWUP

logger = logging.getLogger(__name__)


class FollowUpError(RuntimeError):
    """Raised when a follow-up decision could not be validated safely."""


def decide_followup(
    db: Session,
    question: Question,
    answer: Answer,
    evaluation: Evaluation,
) -> Question | None:
    """Return and stage a bounded follow-up question, if one is warranted."""
    if question.status == "skipped" or question.is_followup:
        return None
    if evaluation.overall_score >= 8.5 or evaluation.overall_score <= 2.0:
        return None

    root_question = question.parent_question if question.is_followup else question
    if root_question is None:
        root_question = question

    settings = get_settings()
    if root_question.id is not None:
        followup_count = db.scalar(
            select(func.count(Question.id)).where(
                Question.session_id == root_question.session_id,
                Question.parent_question_id == root_question.id,
                Question.is_followup.is_(True),
            )
        ) or 0
        if followup_count >= min(settings.MAX_FOLLOWUPS_PER_QUESTION, 1):
            return None

    session_followup_count = db.scalar(
        select(func.count(Question.id)).where(
            Question.session_id == question.session_id,
            Question.is_followup.is_(True),
        )
    ) or 0
    if session_followup_count >= min(settings.MAX_FOLLOWUPS_PER_SESSION, 2):
        return None

    gaps = {
        "weaknesses": evaluation.weaknesses,
        "missing_points": evaluation.missing_points,
    }
    prompt = FOLLOWUP.format(
        role=question.session.role,
        level=question.session.level,
        session_mode=question.session.mode,
        source=question.source,
        question=question.text,
        target_topic=root_question.topic,
        candidate_answer=answer.text,
        correctness=evaluation.correctness,
        relevance=evaluation.relevance,
        depth=evaluation.depth,
        clarity=evaluation.clarity,
        overall_score=evaluation.overall_score,
        gaps=json.dumps(gaps, ensure_ascii=True),
    )
    try:
        decision = llm_service.generate_json(
            prompt,
            FollowUpDecision,
            temperature=0.1,
            suppress_sensitive_logs=True,
        )
        decision = FollowUpDecision.model_validate(decision)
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
            "Follow-up decision failed (cause=%s); answer content omitted",
            type(exc).__name__,
        )
        raise FollowUpError(
            "The follow-up decision was invalid. Please try submitting again."
        ) from exc

    if not decision.should_followup:
        return None
    if decision.target_topic.casefold() != root_question.topic.casefold():
        raise FollowUpError(
            "The follow-up decision targeted a topic outside the original question."
        )
    if decision.followup_question is None:
        raise FollowUpError(
            "The follow-up decision did not include a question."
        )

    followup = Question(
        session_id=question.session_id,
        text=decision.followup_question,
        topic=root_question.topic,
        difficulty=root_question.difficulty,
        order_index=root_question.order_index,
        is_followup=True,
        parent_question_id=root_question.id,
        expected_key_points=root_question.expected_key_points,
        source=root_question.source,
    )
    db.add(followup)
    evaluation.followup_recommended = True
    return followup
