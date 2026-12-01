"""Focused tests for Gemini response parsing, repair, and retries."""

import logging
from collections.abc import Sequence
from types import SimpleNamespace

import pytest
from pydantic import BaseModel

from app.schemas.evaluation import EvaluationOutput, FollowUpDecision
from app.schemas.question import QuestionGenerationOutput
from app.schemas.report import ReportContent
from app.services.llm_service import (
    GeminiLLMService,
    LLMOutputError,
    _to_gemini_response_schema,
)
from app.utils.json_utils import safe_json_parse


class SampleAnswer(BaseModel):
    """Small schema used to verify Pydantic output validation."""

    answer: str
    score: int


class MockGeminiModel:
    """Gemini model double returning queued values or raising queued errors."""

    def __init__(self, responses: Sequence[object]) -> None:
        self.responses = list(responses)
        self.prompts: list[str] = []
        self.generation_configs: list[dict[str, object]] = []
        self.request_options: list[dict[str, object] | None] = []
        self.system_instructions: list[str | None] = []
        self.model_names: list[str | None] = []

    def generate_content(
        self,
        contents: str,
        *,
        generation_config: dict[str, object],
        request_options: dict[str, object] | None = None,
    ) -> object:
        self.prompts.append(contents)
        self.generation_configs.append(generation_config)
        self.request_options.append(request_options)
        response = self.responses.pop(0)
        if isinstance(response, Exception):
            raise response
        return response


def gemini_response(text: str) -> SimpleNamespace:
    """Build a minimal Gemini-like response."""
    return SimpleNamespace(
        text=text,
        usage_metadata=SimpleNamespace(
            prompt_token_count=12,
            candidates_token_count=8,
            total_token_count=20,
        ),
    )


def make_service(model: MockGeminiModel, *, max_retries: int = 0) -> GeminiLLMService:
    """Create the service with a mocked model factory and no credentials."""

    def factory(
        system: str | None,
        model_name: str | None,
    ) -> MockGeminiModel:
        model.system_instructions.append(system)
        model.model_names.append(model_name)
        return model

    return GeminiLLMService(
        model_factory=factory,
        max_retries=max_retries,
        retry_backoff_seconds=0,
    )


def test_generate_text_passes_system_instruction() -> None:
    model = MockGeminiModel([gemini_response("A plain-text response")])

    result = make_service(model).generate_text("Prompt", system="Act as a tutor")

    assert result == "A plain-text response"
    assert model.system_instructions == ["Act as a tutor"]
    assert model.generation_configs[0] == {"temperature": 0.7}
    assert model.request_options[0] == {"timeout": 120}


def test_generate_json_returns_validated_schema() -> None:
    model = MockGeminiModel([gemini_response('{"answer":"42","score":90}')])

    result = make_service(model).generate_json("Answer this", SampleAnswer)

    assert result == SampleAnswer(answer="42", score=90)
    assert model.generation_configs[0]["response_mime_type"] == "application/json"
    assert "response_schema" not in model.generation_configs[0]
    assert model.request_options[0] == {"timeout": 120}


def test_generate_json_can_select_a_task_specific_model() -> None:
    model = MockGeminiModel([gemini_response('{"answer":"42","score":90}')])

    make_service(model).generate_json(
        "Answer this",
        SampleAnswer,
        model_name="evaluation-model",
    )

    assert model.model_names == ["evaluation-model"]


def test_generate_json_can_opt_into_sanitized_response_schema() -> None:
    model = MockGeminiModel([gemini_response('{"answer":"42","score":90}')])

    result = make_service(model).generate_json(
        "Answer this",
        SampleAnswer,
        use_response_schema=True,
    )

    assert result == SampleAnswer(answer="42", score=90)
    assert model.generation_configs[0]["response_mime_type"] == "application/json"
    assert model.generation_configs[0]["response_schema"] == (
        _to_gemini_response_schema(SampleAnswer)
    )


@pytest.mark.parametrize(
    "schema",
    [QuestionGenerationOutput, EvaluationOutput, FollowUpDecision, ReportContent],
)
def test_llm_schemas_serialize_with_legacy_gemini_sdk(
    schema: type[BaseModel],
) -> None:
    """Pydantic output schemas are flattened to fields accepted by the SDK."""
    import google.generativeai as genai

    request = genai.GenerativeModel(model_name="gemini-3.6-flash")._prepare_request(
        contents="Generate interview questions",
        generation_config={
            "response_mime_type": "application/json",
            "response_schema": _to_gemini_response_schema(schema),
        },
        safety_settings=None,
        tools=None,
        tool_config=None,
    )

    assert request.generation_config.response_mime_type == "application/json"
    assert request.generation_config.response_schema is not None


@pytest.mark.parametrize(
    "schema",
    [QuestionGenerationOutput, EvaluationOutput, FollowUpDecision, ReportContent],
)
def test_gemini_response_schemas_omit_unbounded_constraints(
    schema: type[BaseModel],
) -> None:
    """Optional SDK schemas omit keywords that inflate Gemini's serving constraints."""
    prohibited = {
        "minItems",
        "maxItems",
        "minLength",
        "maxLength",
        "minimum",
        "maximum",
        "pattern",
        "format",
        "enum",
        "title",
        "description",
        "min_items",
        "max_items",
    }

    def assert_no_prohibited_keys(value: object) -> None:
        if isinstance(value, dict):
            assert prohibited.isdisjoint(value)
            for child in value.values():
                assert_no_prohibited_keys(child)
        elif isinstance(value, list):
            for child in value:
                assert_no_prohibited_keys(child)

    assert_no_prohibited_keys(_to_gemini_response_schema(schema))


def test_generate_json_logs_validation_response_without_api_key(caplog) -> None:
    raw_response = '{"answer":2,"score":"bad","note":"test-gemini-secret"}'
    model = MockGeminiModel(
        [gemini_response(raw_response), gemini_response(raw_response)]
    )
    service = make_service(model)
    service._api_key = "test-gemini-secret"

    with caplog.at_level(
        logging.WARNING, logger="app.services.llm_service"
    ), pytest.raises(LLMOutputError, match="after one repair attempt"):
        service.generate_json("Answer this", SampleAnswer)

    assert "validation_error=" in caplog.text
    assert raw_response.replace("test-gemini-secret", "[REDACTED]") in caplog.text
    assert "test-gemini-secret" not in caplog.text


def test_generate_json_can_omit_sensitive_validation_data_from_logs(caplog) -> None:
    private_response = (
        '{"answer":"UNIQUE-PRIVATE-RESUME-CONTENT","score":"invalid"}'
    )
    model = MockGeminiModel(
        [gemini_response(private_response), gemini_response(private_response)]
    )

    with caplog.at_level(
        logging.WARNING, logger="app.services.llm_service"
    ), pytest.raises(LLMOutputError):
        make_service(model).generate_json(
            "Parse private resume data",
            SampleAnswer,
            suppress_sensitive_logs=True,
        )

    assert "UNIQUE-PRIVATE-RESUME-CONTENT" not in caplog.text
    assert "sensitive output omitted" in caplog.text
    assert "UNIQUE-PRIVATE-RESUME-CONTENT" in model.prompts[1]


def test_generate_json_repairs_invalid_json_once() -> None:
    model = MockGeminiModel(
        [
            gemini_response("not json"),
            gemini_response('{"answer":"fixed","score":75}'),
        ]
    )

    result = make_service(model).generate_json("Answer this", SampleAnswer)

    assert result == SampleAnswer(answer="fixed", score=75)
    assert len(model.prompts) == 2
    assert "Invalid response:\nnot json" in model.prompts[1]
    assert "did not contain valid JSON" in model.prompts[1]
    assert all(
        config["response_mime_type"] == "application/json"
        and "response_schema" not in config
        for config in model.generation_configs
    )


def test_generate_json_raises_after_repair_failure() -> None:
    model = MockGeminiModel(
        [gemini_response("not json"), gemini_response('{"answer": 2}')]
    )

    with pytest.raises(LLMOutputError, match="after one repair attempt"):
        make_service(model).generate_json("Answer this", SampleAnswer)

    assert len(model.prompts) == 2
    assert all("response_schema" not in config for config in model.generation_configs)


@pytest.mark.parametrize(
    "transient_error",
    [
        TimeoutError("request timed out"),
        RuntimeError("HTTP 503 service unavailable"),
        RuntimeError("HTTP 429 rate limit"),
    ],
)
def test_generate_json_retries_transient_error(
    monkeypatch: pytest.MonkeyPatch, transient_error: Exception
) -> None:
    model = MockGeminiModel(
        [transient_error, gemini_response('{"answer":"ok","score":1}')]
    )
    sleeps: list[float] = []
    monkeypatch.setattr("app.services.llm_service.time.sleep", sleeps.append)

    result = make_service(model, max_retries=1).generate_json(
        "Answer this", SampleAnswer
    )

    assert result == SampleAnswer(answer="ok", score=1)
    assert len(model.prompts) == 2
    assert sleeps == [0]


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ('```json\n{"ok": true,}\n```', {"ok": True}),
        ('prefix [“a”, “b”,] suffix', ["a", "b"]),
        ("{\u2018key\u2019: \u2018value\u2019}", {"key": "value"}),
    ],
)
def test_safe_json_parse_repairs_common_formatting(
    text: str, expected: dict[str, object] | list[object]
) -> None:
    assert safe_json_parse(text) == expected


def test_safe_json_parse_returns_none_when_no_json_exists() -> None:
    assert safe_json_parse("plain text only") is None
