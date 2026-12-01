"""Generation and caching of user-scoped final interview reports."""

import json
import logging

from fastapi import HTTPException, status
from google.api_core import exceptions as google_api_exceptions
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.config import get_settings
from app.models.answer import Answer
from app.models.evaluation import Evaluation
from app.models.interview_session import InterviewSession
from app.models.question import Question
from app.schemas.report import ReportContent, ReportOut, ReportQuestion
from app.services.interview_service import get_session_for_user
from app.services.llm_service import LLMOutputError, llm_service
from app.services.prompts import REPORT

logger = logging.getLogger(__name__)
_DIMENSIONS = ("correctness", "relevance", "depth", "clarity")


class ReportGenerationError(RuntimeError):
    """Raised when a final report could not be generated or validated."""


def _session_data(
    db: Session,
    interview: InterviewSession,
    user_id: int,
) -> tuple[list[Question], dict[int, Answer]]:
    questions = list(
        db.scalars(
            select(Question)
            .where(Question.session_id == interview.id)
            .order_by(Question.order_index, Question.is_followup.desc(), Question.id)
        ).all()
    )
    answers = db.scalars(
        select(Answer)
        .where(
            Answer.session_id == interview.id,
            Answer.user_id == user_id,
        )
        .options(joinedload(Answer.evaluation))
    ).all()
    return questions, {answer.question_id: answer for answer in answers}


def _compute_stats(
    questions: list[Question],
    answers_by_question: dict[int, Answer],
) -> dict[str, object]:
    """Compute every report metric from persisted evaluations, never from the LLM."""
    evaluations = [
        answer.evaluation
        for answer in answers_by_question.values()
        if answer.evaluation is not None
    ]
    dimension_averages = {
        dimension: (
            round(
                sum(getattr(evaluation, dimension) for evaluation in evaluations)
                / len(evaluations),
                1,
            )
            if evaluations
            else 0.0
        )
        for dimension in _DIMENSIONS
    }

    topic_totals: dict[tuple[str, str], list[float | int]] = {}
    for question in questions:
        answer = answers_by_question.get(question.id)
        evaluation = answer.evaluation if answer is not None else None
        if evaluation is None:
            continue
        key = (question.source, question.topic)
        total_and_attempts = topic_totals.setdefault(key, [0.0, 0])
        total_and_attempts[0] += evaluation.overall_score
        total_and_attempts[1] += 1

    topic_averages = [
        {
            "source": source,
            "topic": topic,
            "attempts": int(total_and_attempts[1]),
            "average_score": round(
                float(total_and_attempts[0]) / int(total_and_attempts[1]),
                1,
            ),
        }
        for (source, topic), total_and_attempts in sorted(topic_totals.items())
    ]
    return {
        "overall_score": (
            round(
                sum(evaluation.overall_score for evaluation in evaluations)
                / len(evaluations),
                1,
            )
            if evaluations
            else 0.0
        ),
        "dimension_averages": dimension_averages,
        "topic_averages": topic_averages,
        "answered_count": len(answers_by_question),
        "evaluated_count": len(evaluations),
        "skipped_count": sum(question.status == "skipped" for question in questions),
        "followup_count": sum(question.is_followup for question in questions),
    }


def _build_prompt_data(
    interview: InterviewSession,
    questions: list[Question],
    answers_by_question: dict[int, Answer],
) -> dict[str, object]:
    results = []
    for question in questions:
        answer = answers_by_question.get(question.id)
        evaluation = answer.evaluation if answer is not None else None
        results.append(
            {
                "topic": question.topic,
                "source": question.source,
                "question": question.text,
                "status": "skipped" if question.status == "skipped" else question.status,
                "is_followup": question.is_followup,
                "answer": answer.text if answer is not None else None,
                "transcript": answer.transcript if answer is not None else None,
                "evaluation": (
                    {
                        "correctness": evaluation.correctness,
                        "relevance": evaluation.relevance,
                        "depth": evaluation.depth,
                        "clarity": evaluation.clarity,
                        "overall_score": evaluation.overall_score,
                        "strengths": evaluation.strengths,
                        "weaknesses": evaluation.weaknesses,
                        "missing_points": evaluation.missing_points,
                        "feedback": evaluation.feedback,
                    }
                    if evaluation is not None
                    else None
                ),
            }
        )
    return {
        "role": interview.role,
        "level": interview.level,
        "mode": interview.mode,
        "questions": results,
    }


def _validate_content(content: ReportContent, mode: str) -> ReportContent:
    if (mode == "resume") != (content.resume_insights is not None):
        raise ValueError("Resume insights must be present only for resume-mode reports")
    return content


def _cached_content(report_data: dict[str, object]) -> ReportContent:
    content_data = {
        key: value
        for key, value in report_data.items()
        if key != "_evaluation_ids"
    }
    return ReportContent.model_validate(content_data)


def generate_report(
    db: Session,
    session_id: int,
    user_id: int,
    *,
    force: bool = False,
) -> ReportOut:
    """Return a current report or generate and persist its validated narrative."""
    interview = get_session_for_user(db, session_id, user_id)
    if interview.status != "completed":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="The final report is available after the interview is completed",
        )

    questions, answers_by_question = _session_data(db, interview, user_id)
    evaluations = [
        answer.evaluation
        for answer in answers_by_question.values()
        if answer.evaluation is not None
    ]
    evaluation_ids = sorted(evaluation.id for evaluation in evaluations)
    cached_ids = (
        interview.report_data.get("_evaluation_ids", [])
        if isinstance(interview.report_data, dict)
        else []
    )
    has_new_evaluations = (
        not isinstance(interview.report_data, dict)
        or "_evaluation_ids" not in interview.report_data
        or not isinstance(cached_ids, list)
        or any(evaluation_id not in cached_ids for evaluation_id in evaluation_ids)
    )
    needs_generation = (
        force
        or interview.report_data is None
        or has_new_evaluations
    )

    if needs_generation:
        prompt = REPORT.format(
            session_results=json.dumps(
                _build_prompt_data(interview, questions, answers_by_question),
                ensure_ascii=True,
            )
        )
        settings = get_settings()
        try:
            generated = llm_service.generate_json(
                prompt,
                ReportContent,
                temperature=0.2,
                suppress_sensitive_logs=True,
                model_name=settings.GEMINI_MODEL_EVAL or settings.GEMINI_MODEL,
            )
            content = _validate_content(
                ReportContent.model_validate(generated),
                interview.mode,
            )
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
                "Final report generation failed (cause=%s); interview content omitted",
                type(exc).__name__,
            )
            raise ReportGenerationError(
                "The final report could not be generated. Please try again."
            ) from exc

        interview.report_data = content.model_dump(mode="json")
        interview.report_data["_evaluation_ids"] = evaluation_ids
        db.commit()
        db.refresh(interview)
    else:
        if not isinstance(interview.report_data, dict):
            raise ReportGenerationError("The saved report is invalid and could not be displayed.")
        try:
            content = _validate_content(
                _cached_content(interview.report_data),
                interview.mode,
            )
        except (ValidationError, TypeError, ValueError) as exc:
            logger.error("Stored report for session %s is invalid", session_id)
            raise ReportGenerationError(
                "The saved report is invalid and could not be displayed."
            ) from exc

    stats = _compute_stats(questions, answers_by_question)
    interview.overall_score = stats["overall_score"]
    db.commit()

    question_reports = [
        ReportQuestion(
            question_id=question.id,
            question=question.text,
            topic=question.topic,
            is_followup=question.is_followup,
            status=question.status,
            answer_text=(
                answers_by_question[question.id].text
                if question.id in answers_by_question
                else None
            ),
            transcript=(
                answers_by_question[question.id].transcript
                if question.id in answers_by_question
                else None
            ),
            evaluation=(
                answers_by_question[question.id].evaluation
                if question.id in answers_by_question
                else None
            ),
        )
        for question in questions
    ]
    return ReportOut(
        **content.model_dump(),
        session_id=interview.id,
        role=interview.role,
        level=interview.level,
        mode=interview.mode,
        created_at=interview.created_at,
        resume_summary=interview.resume_summary,
        **stats,
        questions=question_reports,
    )


def regenerate_report(db: Session, session_id: int, user_id: int) -> ReportOut:
    """Force generation of a new narrative for an owned completed session."""
    return generate_report(db, session_id, user_id, force=True)
