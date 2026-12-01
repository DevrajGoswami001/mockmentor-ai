"""Question generation tests with a mocked LLM."""

import pytest
from google.api_core import exceptions as google_api_exceptions

from app.schemas.question import GeneratedQuestion, QuestionGenerationOutput
from app.schemas.resume import ResumeProfile
from app.services import question_service
from app.services.llm_service import LLMOutputError
from app.services.question_service import QuestionGenerationError, generate_questions


def _generated_questions() -> QuestionGenerationOutput:
    """Return a realistic two-topic mocked LLM response."""
    return QuestionGenerationOutput(
        questions=[
            GeneratedQuestion(
                text="How would you design a versioned REST API?",
                topic="APIs",
                difficulty="medium",
                expected_key_points=["Backward compatibility", "Version strategy"],
            ),
            GeneratedQuestion(
                text="How would you prevent duplicate database writes?",
                topic="Databases",
                difficulty="medium",
                expected_key_points=["Transactions", "Idempotency"],
            ),
        ]
    )


def _resume_profile() -> ResumeProfile:
    return ResumeProfile(
        name="Alex Morgan",
        summary="Backend engineer.",
        skills=["Python"],
        projects=[
            {
                "name": "Inventory API",
                "description": "Built an inventory service.",
                "tech_stack": ["FastAPI"],
            }
        ],
        experience=[],
        education=[],
    )


def test_generate_questions_returns_schema_validated_output(monkeypatch) -> None:
    """The service returns the validated Pydantic response including private points."""
    monkeypatch.setattr(
        question_service.llm_service,
        "generate_json",
        lambda prompt, schema: _generated_questions(),
    )

    output = generate_questions(
        role="Backend Developer",
        level="intermediate",
        topics=["APIs", "Databases"],
        count=2,
    )

    assert isinstance(output, QuestionGenerationOutput)
    assert len(output.questions) == 2
    assert output.questions[0].expected_key_points == [
        "Backward compatibility",
        "Version strategy",
    ]


def test_question_prompt_includes_exact_count_and_typed_example(monkeypatch) -> None:
    prompts: list[str] = []

    def capture_prompt(prompt, schema):
        prompts.append(prompt)
        return _generated_questions()

    monkeypatch.setattr(
        question_service.llm_service,
        "generate_json",
        capture_prompt,
    )

    generate_questions(
        role="Backend Developer",
        level="intermediate",
        topics=["APIs", "Databases"],
        count=2,
    )

    assert "return exactly this many questions" in prompts[0]
    assert "include exactly 2 items" in prompts[0]
    assert '"difficulty": "medium"' in prompts[0]
    assert '"expected_key_points": ["Identify a measurable improvement"]' in prompts[0]
    assert '"topic": "APIs"' in prompts[0]


def test_generate_questions_trims_excess_questions(monkeypatch) -> None:
    generated = _generated_questions()
    generated.questions.append(
        GeneratedQuestion(
            text="How do you monitor database query performance?",
            topic="Databases",
            difficulty="medium",
            expected_key_points=["Query plans"],
        )
    )
    calls: list[str] = []

    def generate(prompt, schema):
        calls.append(prompt)
        return generated

    monkeypatch.setattr(question_service.llm_service, "generate_json", generate)

    output = generate_questions(
        role="Backend Developer",
        level="intermediate",
        topics=["APIs", "Databases"],
        count=2,
    )

    assert len(calls) == 1
    assert len(output.questions) == 2


def test_generate_questions_repairs_missing_questions(monkeypatch) -> None:
    responses = [
        QuestionGenerationOutput(questions=[_generated_questions().questions[0]]),
        QuestionGenerationOutput(questions=[_generated_questions().questions[1]]),
    ]
    prompts: list[str] = []

    def generate(prompt, schema):
        prompts.append(prompt)
        return responses.pop(0)

    monkeypatch.setattr(question_service.llm_service, "generate_json", generate)

    output = generate_questions(
        role="Backend Developer",
        level="intermediate",
        topics=["APIs", "Databases"],
        count=2,
    )

    assert len(output.questions) == 2
    assert "exactly 1 new question(s)" in prompts[1]


def test_generate_questions_repeated_count_failure_has_safe_diagnostics(
    monkeypatch,
    caplog,
) -> None:
    one_question = QuestionGenerationOutput(
        questions=[_generated_questions().questions[0]]
    )
    responses = [one_question, QuestionGenerationOutput(questions=[])]
    calls = 0

    def generate(prompt, schema):
        nonlocal calls
        calls += 1
        return responses.pop(0)

    monkeypatch.setattr(question_service.llm_service, "generate_json", generate)

    with pytest.raises(
        QuestionGenerationError,
        match="generated questions did not meet the requested format or topics",
    ):
        generate_questions(
            role="Backend Developer",
            level="intermediate",
            topics=["APIs", "Databases"],
            count=2,
        )

    assert calls == 2
    assert "check=question_count_after_repair expected_count=2 actual_count=1" in caplog.text


def test_resume_mode_generates_only_resume_questions(monkeypatch) -> None:
    prompts: list[str] = []
    output = QuestionGenerationOutput(
        questions=[
            GeneratedQuestion(
                text="Why did you choose FastAPI for the Inventory API?",
                topic="Inventory API",
                difficulty="medium",
                expected_key_points=["Design trade-offs"],
                source="resume",
            ),
            GeneratedQuestion(
                text="How have you used Python to handle failures in this project?",
                topic="Python",
                difficulty="medium",
                expected_key_points=["Error handling"],
                source="resume",
            ),
        ]
    )

    def capture_prompt(prompt, schema, **kwargs):
        prompts.append(prompt)
        assert kwargs["suppress_sensitive_logs"] is True
        return output

    monkeypatch.setattr(
        question_service.llm_service,
        "generate_json",
        capture_prompt,
    )

    generated = generate_questions(
        role="Backend Developer",
        level="intermediate",
        topics=[],
        count=2,
        resume_profile=_resume_profile(),
        mode="resume",
    )

    assert all(question.source == "resume" for question in generated.questions)
    assert "Generate exactly 2 interview questions" in prompts[0]
    assert "Do not generate generic role or topic questions." in prompts[0]

def test_generate_questions_rejects_unselected_topics(monkeypatch) -> None:
    """The model cannot introduce topics outside the selected set."""
    invalid_output = _generated_questions()
    invalid_output.questions[1].topic = "Security"
    monkeypatch.setattr(
        question_service.llm_service,
        "generate_json",
        lambda prompt, schema: invalid_output,
    )

    with pytest.raises(
        QuestionGenerationError,
        match="generated questions did not meet the requested format or topics",
    ):
        generate_questions(
            role="Backend Developer",
            level="intermediate",
            topics=["APIs", "Databases"],
            count=2,
        )


def test_generate_questions_respects_resume_ratio_and_topic_source(monkeypatch) -> None:
    prompts: list[str] = []
    output = QuestionGenerationOutput(
        questions=[
            GeneratedQuestion(
                text="How would you design a reliable API?",
                topic="APIs",
                difficulty="medium",
                expected_key_points=["Explain error handling"],
                source="role",
            ),
            GeneratedQuestion(
                text="Why did you choose FastAPI for the Inventory API?",
                topic="Inventory API",
                difficulty="medium",
                expected_key_points=["Discuss design trade-offs"],
                source="resume",
            ),
        ]
    )

    def capture_prompt(prompt, schema, **kwargs):
        prompts.append(prompt)
        assert kwargs["suppress_sensitive_logs"] is True
        return output

    monkeypatch.setattr(
        question_service.llm_service,
        "generate_json",
        capture_prompt,
    )

    generated = generate_questions(
        role="Backend Developer",
        level="intermediate",
        topics=["APIs", "Databases"],
        count=2,
        resume_profile=_resume_profile(),
        resume_question_ratio=50,
    )

    assert [question.source for question in generated.questions] == ["role", "resume"]
    assert generated.questions[1].topic == "Inventory API"
    assert "Required resume-based questions: exactly 1" in prompts[0]
    assert "Inventory API" in prompts[0]


def test_zero_resume_ratio_preserves_role_only_generation(monkeypatch) -> None:
    profile = ResumeProfile(
        name="Private Resume Name",
        summary="Private resume content.",
        skills=["Private Skill"],
        projects=[],
        experience=[],
        education=[],
    )
    prompts: list[str] = []

    def capture_prompt(prompt, schema):
        prompts.append(prompt)
        return _generated_questions()

    monkeypatch.setattr(
        question_service.llm_service,
        "generate_json",
        capture_prompt,
    )

    generated = generate_questions(
        role="Backend Developer",
        level="intermediate",
        topics=["APIs", "Databases"],
        count=2,
        resume_profile=profile,
        resume_question_ratio=0,
    )

    assert all(question.source == "role" for question in generated.questions)
    assert "Private Resume Name" not in prompts[0]
    assert "Private Skill" not in prompts[0]


def test_resume_question_count_must_match_requested_ratio(monkeypatch) -> None:
    monkeypatch.setattr(
        question_service.llm_service,
        "generate_json",
        lambda prompt, schema, **kwargs: _generated_questions(),
    )

    with pytest.raises(QuestionGenerationError):
        generate_questions(
            role="Backend Developer",
            level="intermediate",
            topics=["APIs", "Databases"],
            count=2,
            resume_profile=_resume_profile(),
            resume_question_ratio=50,
        )


def test_resume_question_failure_does_not_log_resume_data(monkeypatch, caplog) -> None:
    private_text = "UNIQUE-PRIVATE-RESUME-QUESTION-DATA"

    def fail_generation(prompt, schema, **kwargs):
        assert private_text in prompt
        raise LLMOutputError(private_text)

    monkeypatch.setattr(
        question_service.llm_service,
        "generate_json",
        fail_generation,
    )

    with pytest.raises(QuestionGenerationError):
        generate_questions(
            role="Backend Developer",
            level="intermediate",
            topics=["APIs", "Databases"],
            count=2,
            resume_profile=ResumeProfile(
                name=private_text,
                summary="Backend engineer.",
                skills=["Python"],
                projects=[],
                experience=[],
                education=[],
            ),
            resume_question_ratio=50,
        )

    assert private_text not in caplog.text


def test_generate_questions_handles_bad_json(monkeypatch) -> None:
    """LLM parse errors become a clear service error."""
    def raise_bad_json(prompt, schema):
        raise LLMOutputError("Gemini response did not contain valid JSON")

    monkeypatch.setattr(
        question_service.llm_service,
        "generate_json",
        raise_bad_json,
    )

    with pytest.raises(
        QuestionGenerationError,
        match="Gemini returned JSON that did not match the question schema",
    ):
        generate_questions(
            role="Backend Developer",
            level="intermediate",
            topics=["APIs", "Databases"],
            count=2,
        )


@pytest.mark.parametrize(
    ("error", "expected_message"),
    [
        (
            google_api_exceptions.InvalidArgument("private request detail"),
            "Gemini rejected the request format. Please try again later.",
        ),
        (
            google_api_exceptions.PermissionDenied("private credential detail"),
            "Gemini authentication failed. Please contact support.",
        ),
        (
            google_api_exceptions.Unauthenticated("private credential detail"),
            "Gemini authentication failed. Please contact support.",
        ),
        (
            google_api_exceptions.NotFound("private model detail"),
            "The configured Gemini model is unavailable.",
        ),
        (
            google_api_exceptions.ResourceExhausted("private quota detail"),
            "Gemini request limits were reached. Please try again shortly.",
        ),
    ],
)
def test_generate_questions_maps_google_api_errors_safely(
    monkeypatch,
    error: Exception,
    expected_message: str,
) -> None:
    def raise_api_error(prompt, schema):
        raise error

    monkeypatch.setattr(
        question_service.llm_service,
        "generate_json",
        raise_api_error,
    )

    with pytest.raises(QuestionGenerationError) as exc_info:
        generate_questions(
            role="Backend Developer",
            level="intermediate",
            topics=["APIs", "Databases"],
            count=2,
        )

    assert str(exc_info.value) == f"Question generation failed: {expected_message}"
    assert "private" not in str(exc_info.value)
