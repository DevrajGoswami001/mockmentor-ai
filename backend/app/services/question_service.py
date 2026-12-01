"""Generate and validate role-based or resume-only interview questions."""

from collections import Counter
import json
import logging
import re
import traceback
from typing import Literal

from google.api_core import exceptions as google_api_exceptions
from pydantic import ValidationError

from app.schemas.question import GeneratedQuestion, QuestionGenerationOutput
from app.schemas.resume import ResumeProfile
from app.services.llm_service import LLMOutputError, llm_service
from app.services.prompts import QUESTION_GENERATION, RESUME_QUESTION_GENERATION

logger = logging.getLogger(__name__)
QuestionMode = Literal["role", "resume"]

MAX_RESUME_CONTEXT_CHARS = 12_000


class QuestionGenerationError(RuntimeError):
    """Raised when question generation fails or violates the requested options."""


class QuestionValidationError(ValueError):
    """A validation failure with safe, non-content diagnostic metadata."""

    def __init__(
        self,
        check_name: str,
        *,
        expected_count: int | None = None,
        actual_count: int | None = None,
    ) -> None:
        self.check_name = check_name
        self.expected_count = expected_count
        self.actual_count = actual_count
        super().__init__(f"Question validation failed: {check_name}")


def _log_generation_failure(
    error: Exception,
    *,
    sensitive_context: bool = False,
) -> None:
    """Log failure diagnostics without exposing generated or resume-derived text."""
    stack = "Traceback (most recent call last):\n" + "\n".join(
        f'  File "{frame.filename}", line {frame.lineno}, in {frame.name}'
        for frame in traceback.extract_tb(error.__traceback__)
    )
    if isinstance(error, QuestionValidationError):
        logger.error(
            "Question validation failed "
            "(check=%s expected_count=%s actual_count=%s)\n%s",
            error.check_name,
            error.expected_count,
            error.actual_count,
            stack,
        )
        return

    if sensitive_context:
        logger.error(
            "Resume-based question generation failed (cause=%s); "
            "sensitive output omitted\n%s",
            type(error).__name__,
            stack,
        )
        return

    logger.error(
        "Question generation failed (cause=%s)\n%s",
        type(error).__name__,
        stack,
    )


def _failure_reason(error: Exception) -> str:
    """Map internal LLM failures to short messages that are safe for API clients."""
    if isinstance(error, (LLMOutputError, ValidationError)):
        return "Gemini returned JSON that did not match the question schema."
    if isinstance(error, QuestionValidationError):
        return "The generated questions did not meet the requested format or topics."

    if isinstance(error, google_api_exceptions.InvalidArgument):
        return "Gemini rejected the request format. Please try again later."
    if isinstance(
        error,
        (
            google_api_exceptions.PermissionDenied,
            google_api_exceptions.Unauthenticated,
        ),
    ):
        return "Gemini authentication failed. Please contact support."
    if isinstance(error, google_api_exceptions.NotFound):
        return "The configured Gemini model is unavailable."
    if isinstance(error, google_api_exceptions.ResourceExhausted):
        return "Gemini request limits were reached. Please try again shortly."

    error_text = str(error).casefold()
    error_type = type(error).__name__.casefold()
    status_code = getattr(error, "status_code", None)
    if status_code is None:
        status_code = getattr(error, "code", None)
        if callable(status_code):
            status_code = status_code()
    try:
        status_code = int(status_code)
    except (TypeError, ValueError):
        match = re.search(r"\b(401|403|404|429|5\d{2})\b", error_text)
        status_code = int(match.group(1)) if match else None

    if status_code == 401 or status_code == 403:
        return "Gemini rejected the configured API key."
    if status_code == 404 or "notfound" in error_type:
        return "The configured Gemini model is unavailable."
    if status_code == 429:
        return "Gemini rate limits were reached. Please try again shortly."
    if status_code is not None and status_code >= 500:
        return "Gemini is temporarily unavailable. Please try again shortly."
    if "schema" in error_text and isinstance(error, (TypeError, ValueError)):
        return "The Gemini response schema is incompatible with the configured SDK."
    if isinstance(error, (TypeError, ValueError)):
        return "The generated questions did not meet the requested format or topics."
    if isinstance(error, TimeoutError) or "timeout" in error_text:
        return "The Gemini request timed out. Please try again."
    return (
        "The Gemini request could not be completed. Check the server logs for details."
    )


def _compact_resume_context(profile: ResumeProfile) -> str:
    """Serialize only bounded, question-relevant profile fields."""
    compact: dict[str, object] = {
        "name": profile.name[:100],
        "skills": [skill[:60] for skill in profile.skills[:20]],
        "projects": [
            {
                "name": project.name[:100],
                "description": project.description[:240],
                "tech_stack": [technology[:50] for technology in project.tech_stack[:5]],
            }
            for project in profile.projects[:8]
        ],
        "experience": [
            {
                "company": experience.company[:80],
                "role": experience.role[:80],
                "highlights": [item[:120] for item in experience.highlights[:3]],
            }
            for experience in profile.experience[:6]
        ],
    }

    context = json.dumps(compact, ensure_ascii=False, separators=(",", ":"))
    while len(context) > MAX_RESUME_CONTEXT_CHARS:
        experience = compact["experience"]
        projects = compact["projects"]
        skills = compact["skills"]
        if isinstance(experience, list) and experience:
            experience.pop()
        elif isinstance(projects, list) and projects:
            projects.pop()
        elif isinstance(skills, list) and skills:
            skills.pop()
        else:
            compact["name"] = str(compact["name"])[:100]
            break
        context = json.dumps(compact, ensure_ascii=False, separators=(",", ":"))
    return context


def _select_expected_sources(
    questions: list[GeneratedQuestion],
    role_count: int,
    resume_count: int,
) -> list[GeneratedQuestion]:
    """Keep the requested number of each source while preserving response order."""
    selected_role: set[int] = set()
    selected_resume: set[int] = set()
    for index, question in enumerate(questions):
        if question.source == "role" and len(selected_role) < role_count:
            selected_role.add(index)
        elif question.source == "resume" and len(selected_resume) < resume_count:
            selected_resume.add(index)
    selected_indexes = selected_role | selected_resume
    return [
        question
        for index, question in enumerate(questions)
        if index in selected_indexes
    ]


def _call_generation(prompt: str, *, sensitive_context: bool) -> QuestionGenerationOutput:
    if sensitive_context:
        generated = llm_service.generate_json(
            prompt,
            QuestionGenerationOutput,
            suppress_sensitive_logs=True,
        )
    else:
        generated = llm_service.generate_json(prompt, QuestionGenerationOutput)
    return QuestionGenerationOutput.model_validate(generated)


def _count_repair_prompt(
    original_prompt: str,
    *,
    missing_role_count: int,
    missing_resume_count: int,
    existing_questions: list[GeneratedQuestion],
) -> str:
    missing_count = missing_role_count + missing_resume_count
    return (
        f"{original_prompt}\n\n"
        "Repair the incomplete question set. Return only the additional questions "
        f"that are missing: exactly {missing_count} new question(s).\n"
        f"- Missing role questions: {missing_role_count}.\n"
        f"- Missing resume questions: {missing_resume_count}.\n"
        "- Do not repeat any of these existing question texts:\n"
        + json.dumps(
            [question.text[:160] for question in existing_questions],
            ensure_ascii=False,
            separators=(",", ":"),
        )
    )


def generate_questions(
    role: str,
    level: str,
    topics: list[str],
    count: int,
    resume_profile: ResumeProfile | None = None,
    resume_question_ratio: int = 0,
    mode: QuestionMode = "role",
) -> QuestionGenerationOutput:
    """Generate an exact, topic-balanced set for role or resume-only practice."""
    if not role.strip():
        raise ValueError("Role must not be empty")
    if not level.strip():
        raise ValueError("Level must not be empty")
    if count < 1 or count > 20:
        raise ValueError("Question count must be between 1 and 20")
    if mode == "role":
        if not topics or any(not topic.strip() for topic in topics):
            raise ValueError("At least one non-empty topic is required")
        if len(set(topics)) != len(topics):
            raise ValueError("Topics must not contain duplicates")
        if not 0 <= resume_question_ratio <= 70:
            raise ValueError("Resume question ratio must be between 0 and 70")
        if resume_question_ratio > 0 and resume_profile is None:
            raise ValueError("A parsed resume profile is required for resume questions")
        resume_count = (
            (count * resume_question_ratio + 50) // 100
            if resume_profile is not None and resume_question_ratio > 0
            else 0
        )
        role_count = count - resume_count
    else:
        if resume_profile is None:
            raise ValueError("A parsed resume profile is required for resume-only mode")
        resume_question_ratio = 100
        resume_count = count
        role_count = 0

    include_resume_context = resume_count > 0 and resume_profile is not None
    resume_context = (
        _compact_resume_context(resume_profile)
        if include_resume_context and resume_profile is not None
        else "No candidate profile supplied. Generate role/topic questions only."
    )
    if mode == "resume":
        prompt = RESUME_QUESTION_GENERATION.format(
            job_role=role,
            level=level,
            question_count=count,
            resume_context=resume_context,
        )
    else:
        prompt = QUESTION_GENERATION.format(
            job_role=role,
            level=level,
            topics=", ".join(topics),
            question_count=count,
            example_topic=topics[0],
            resume_question_ratio=resume_question_ratio,
            resume_question_count=resume_count,
            role_question_count=role_count,
            resume_context=resume_context,
        )

    try:
        generated = _call_generation(prompt, sensitive_context=include_resume_context)
        initial_question_count = len(generated.questions)
        selected = _select_expected_sources(
            generated.questions,
            role_count,
            resume_count,
        )
        if len(selected) != count:
            current_role_count = sum(q.source == "role" for q in selected)
            current_resume_count = sum(q.source == "resume" for q in selected)
            missing_role_count = role_count - current_role_count
            missing_resume_count = resume_count - current_resume_count
            repair_prompt = _count_repair_prompt(
                prompt,
                missing_role_count=missing_role_count,
                missing_resume_count=missing_resume_count,
                existing_questions=selected,
            )
            repaired = _call_generation(
                repair_prompt,
                sensitive_context=include_resume_context,
            )
            repaired_questions = _select_expected_sources(
                repaired.questions,
                missing_role_count,
                missing_resume_count,
            )
            selected = _select_expected_sources(
                [*selected, *repaired_questions],
                role_count,
                resume_count,
            )
            generated = repaired

        if len(selected) != count:
            raise QuestionValidationError(
                "question_count_after_repair",
                expected_count=count,
                actual_count=len(selected),
            )

        if initial_question_count != count:
            logger.info(
                "Question count normalized (expected_count=%s actual_count=%s)",
                count,
                initial_question_count,
            )
        output = QuestionGenerationOutput(questions=selected)
        _validate_generated_questions(
            output,
            count,
            topics,
            role_count,
            resume_count,
            resume_profile if include_resume_context else None,
            mode,
        )
    except Exception as exc:
        _log_generation_failure(
            exc,
            sensitive_context=include_resume_context or mode == "resume",
        )
        raise QuestionGenerationError(
            f"Question generation failed: {_failure_reason(exc)}"
        ) from exc

    return output


def _validate_generated_questions(
    output: QuestionGenerationOutput,
    count: int,
    topics: list[str],
    role_count: int,
    resume_count: int,
    resume_profile: ResumeProfile | None,
    mode: QuestionMode,
) -> None:
    """Enforce exact count, source, topic, uniqueness, and project distribution."""
    if len(output.questions) != count:
        raise QuestionValidationError(
            "question_count",
            expected_count=count,
            actual_count=len(output.questions),
        )

    normalized_texts = [
        re.sub(r"\s+", " ", question.text).strip().casefold()
        for question in output.questions
    ]
    duplicate_count = count - len(set(normalized_texts))
    if duplicate_count:
        raise QuestionValidationError(
            "duplicate_questions",
            expected_count=0,
            actual_count=duplicate_count,
        )

    role_questions = [
        question for question in output.questions if question.source == "role"
    ]
    resume_questions = [
        question for question in output.questions if question.source == "resume"
    ]
    if len(role_questions) != role_count or len(resume_questions) != resume_count:
        raise QuestionValidationError(
            "question_source_counts",
            expected_count=resume_count,
            actual_count=len(resume_questions),
        )
    if mode == "resume" and role_questions:
        raise QuestionValidationError(
            "resume_only_source",
            expected_count=0,
            actual_count=len(role_questions),
        )

    unknown_role_topics = sum(
        question.topic not in topics for question in role_questions
    )
    if unknown_role_topics:
        raise QuestionValidationError(
            "unselected_role_topics",
            expected_count=0,
            actual_count=unknown_role_topics,
        )

    valid_resume_topics = (
        {
            topic.casefold()
            for topic in [
                *(project.name for project in resume_profile.projects),
                *resume_profile.skills,
            ]
        }
        if resume_profile is not None
        else set()
    )
    invalid_resume_topics = sum(
        question.topic.casefold() not in valid_resume_topics
        for question in resume_questions
    )
    if invalid_resume_topics:
        raise QuestionValidationError(
            "resume_topic_not_in_profile",
            expected_count=0,
            actual_count=invalid_resume_topics,
        )

    if topics and role_questions:
        topic_counts = {
            topic: sum(question.topic == topic for question in role_questions)
            for topic in topics
        }
        covered_topics = sum(value > 0 for value in topic_counts.values())
        if role_count >= len(topics) and covered_topics != len(topics):
            raise QuestionValidationError(
                "role_topic_coverage",
                expected_count=len(topics),
                actual_count=covered_topics,
            )
        topic_spread = max(topic_counts.values()) - min(topic_counts.values())
        if topic_spread > 1:
            raise QuestionValidationError(
                "role_topic_balance",
                expected_count=1,
                actual_count=topic_spread,
            )

    if mode == "resume" and resume_profile is not None:
        project_topics = {project.name.casefold() for project in resume_profile.projects}
        project_question_counts = Counter(
            question.topic.casefold()
            for question in resume_questions
            if question.topic.casefold() in project_topics
        )
        if len(project_topics) > 1 and project_question_counts:
            most_used_project = max(project_question_counts.values())
            if most_used_project > 2:
                raise QuestionValidationError(
                    "project_question_limit",
                    expected_count=2,
                    actual_count=most_used_project,
                )
