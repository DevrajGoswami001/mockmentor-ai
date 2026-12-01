"""Resume upload, privacy, parsing, and ownership tests."""

from io import BytesIO

from docx import Document
from fastapi.testclient import TestClient
from pypdf import PdfReader
from sqlalchemy import select

from app.core.config import get_settings
from app.core.security import create_access_token
from app.models.interview_session import InterviewSession
from app.models.resume import Resume
from app.models.user import User
from app.schemas.question import GeneratedQuestion, QuestionGenerationOutput
from app.schemas.resume import ResumeProfile
from app.services import interview_service
from app.services import resume_service
from app.services.llm_service import LLMOutputError
from app.services.question_service import QuestionGenerationError
from scripts.seed_roles import seed_roles


def _make_pdf(text: str) -> bytes:
    """Create a small single-page PDF with an extractable text string."""
    escaped_text = text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
    stream = (
        "BT\n/F1 12 Tf\n50 250 Td\n"
        f"({escaped_text}) Tj\nET\n"
    ).encode("ascii")
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        (
            b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 300 300] "
            b"/Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>"
        ),
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
        b"<< /Length " + str(len(stream)).encode("ascii") + b" >>\nstream\n"
        + stream
        + b"endstream",
    ]
    pdf = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for index, obj in enumerate(objects, start=1):
        offsets.append(len(pdf))
        pdf.extend(f"{index} 0 obj\n".encode("ascii"))
        pdf.extend(obj)
        pdf.extend(b"\nendobj\n")
    xref_offset = len(pdf)
    pdf.extend(b"xref\n0 6\n0000000000 65535 f \n")
    for offset in offsets[1:]:
        pdf.extend(f"{offset:010d} 00000 n \n".encode("ascii"))
    pdf.extend(
        b"trailer\n<< /Size 6 /Root 1 0 R >>\nstartxref\n"
        + str(xref_offset).encode("ascii")
        + b"\n%%EOF\n"
    )
    assert PdfReader(BytesIO(bytes(pdf))).pages[0].extract_text().strip() == text
    return bytes(pdf)


def _make_docx(text: str) -> bytes:
    document = Document()
    document.add_paragraph(text)
    buffer = BytesIO()
    document.save(buffer)
    return buffer.getvalue()


def _profile() -> ResumeProfile:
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


def _mock_profile_parser(monkeypatch) -> None:
    monkeypatch.setattr(
        resume_service.llm_service,
        "generate_json",
        lambda prompt, schema, **kwargs: _profile(),
    )


def test_upload_pdf_extracts_and_returns_profile_without_private_paths(
    authenticated_client: TestClient,
    monkeypatch,
    tmp_path,
) -> None:
    monkeypatch.setattr(get_settings(), "RESUME_DIR", str(tmp_path / "resumes"))
    _mock_profile_parser(monkeypatch)
    response = authenticated_client.post(
        "/api/v1/resumes",
        files={"file": ("Alex Morgan.pdf", _make_pdf("Alex Morgan Backend Resume"), "application/pdf")},
    )

    assert response.status_code == 201
    result = response.json()
    assert result["parsed_profile"]["name"] == "Alex Morgan"
    assert result["is_active"] is True
    assert "extracted_text" not in result
    assert "file_path" not in result


def test_upload_docx_is_supported(
    authenticated_client: TestClient,
    monkeypatch,
    tmp_path,
) -> None:
    monkeypatch.setattr(get_settings(), "RESUME_DIR", str(tmp_path / "resumes"))
    _mock_profile_parser(monkeypatch)
    response = authenticated_client.post(
        "/api/v1/resumes",
        files={"file": ("candidate.docx", _make_docx("Candidate DOCX resume"), "application/octet-stream")},
    )

    assert response.status_code == 201
    assert response.json()["original_filename"] == "candidate.docx"


def test_upload_rejects_wrong_types_and_oversized_files(
    authenticated_client: TestClient,
) -> None:
    wrong_extension = authenticated_client.post(
        "/api/v1/resumes",
        files={"file": ("resume.txt", b"resume text", "text/plain")},
    )
    invalid_signature = authenticated_client.post(
        "/api/v1/resumes",
        files={"file": ("resume.pdf", b"not a pdf", "application/pdf")},
    )
    oversized = authenticated_client.post(
        "/api/v1/resumes",
        files={"file": ("large.pdf", b"x" * (5 * 1024 * 1024 + 1), "application/pdf")},
    )

    assert wrong_extension.status_code == 422
    assert invalid_signature.status_code == 422
    assert oversized.status_code == 422
    assert "5 MB" in oversized.json()["error"]["message"]


def test_empty_pdf_reports_no_readable_text(authenticated_client: TestClient) -> None:
    response = authenticated_client.post(
        "/api/v1/resumes",
        files={"file": ("empty.pdf", _make_pdf(""), "application/pdf")},
    )

    assert response.status_code == 422
    assert response.json()["error"]["message"] == "No readable text found"


def test_parse_failure_stores_raw_text_but_never_returns_or_logs_it(
    authenticated_client: TestClient,
    monkeypatch,
    tmp_path,
    caplog,
    test_db,
) -> None:
    private_text = "UNIQUE-PRIVATE-RESUME-CONTENT"
    monkeypatch.setattr(get_settings(), "RESUME_DIR", str(tmp_path / "resumes"))

    def fail_parse(prompt, schema, **kwargs):
        assert private_text in prompt
        raise LLMOutputError(private_text)

    monkeypatch.setattr(resume_service.llm_service, "generate_json", fail_parse)
    response = authenticated_client.post(
        "/api/v1/resumes",
        files={"file": ("private.pdf", _make_pdf(private_text), "application/pdf")},
    )

    assert response.status_code == 502
    assert private_text not in response.text
    assert private_text not in caplog.text
    resume = test_db.scalar(select(Resume))
    assert resume is not None
    assert private_text in resume.extracted_text
    assert resume.parsed_profile is None


def test_resume_isolation_and_delete_remove_profile_and_file(
    authenticated_client: TestClient,
    client: TestClient,
    test_db,
    monkeypatch,
    tmp_path,
) -> None:
    monkeypatch.setattr(get_settings(), "RESUME_DIR", str(tmp_path / "resumes"))
    _mock_profile_parser(monkeypatch)
    uploaded = authenticated_client.post(
        "/api/v1/resumes",
        files={"file": ("owned.pdf", _make_pdf("Owned resume profile"), "application/pdf")},
    )
    resume_id = uploaded.json()["id"]
    second_uploaded = authenticated_client.post(
        "/api/v1/resumes",
        files={"file": ("second.pdf", _make_pdf("Second resume profile"), "application/pdf")},
    )
    second_resume_id = second_uploaded.json()["id"]
    assert second_uploaded.json()["is_active"] is False
    activated = authenticated_client.patch(
        f"/api/v1/resumes/{second_resume_id}/activate"
    )
    assert activated.status_code == 200
    assert activated.json()["is_active"] is True

    resume = test_db.get(Resume, resume_id)
    assert resume is not None
    saved_file = tmp_path / "resumes" / resume.file_path
    assert saved_file.is_file()

    other_user = User(
        email="resume-other@example.test",
        full_name="Other User",
        hashed_password="unused",
    )
    test_db.add(other_user)
    test_db.commit()
    other_headers = {
        "Authorization": f"Bearer {create_access_token(str(other_user.id))}"
    }

    assert client.get(f"/api/v1/resumes/{resume_id}", headers=other_headers).status_code == 404
    assert client.delete(f"/api/v1/resumes/{resume_id}", headers=other_headers).status_code == 404
    assert client.patch(
        f"/api/v1/resumes/{resume_id}/activate",
        headers=other_headers,
    ).status_code == 404

    deleted = authenticated_client.delete(f"/api/v1/resumes/{resume_id}")
    assert deleted.status_code == 204
    assert not saved_file.exists()
    test_db.expire_all()
    assert test_db.get(Resume, resume_id) is None
    assert test_db.get(Resume, second_resume_id).is_active is True


def test_resume_session_options_are_user_scoped(
    authenticated_client: TestClient,
    client: TestClient,
    test_db,
    monkeypatch,
    tmp_path,
) -> None:
    monkeypatch.setattr(get_settings(), "RESUME_DIR", str(tmp_path / "resumes"))
    _mock_profile_parser(monkeypatch)
    seed_roles(test_db)
    uploaded = authenticated_client.post(
        "/api/v1/resumes",
        files={"file": ("owned.pdf", _make_pdf("Owned resume profile"), "application/pdf")},
    )
    resume_id = uploaded.json()["id"]
    request_data = {
        "role": "python-backend-developer",
        "level": "intermediate",
        "topics": ["APIs"],
        "total_questions": 5,
        "resume_id": resume_id,
        "resume_question_ratio": 40,
    }
    assert authenticated_client.post(
        "/api/v1/interviews",
        json={**request_data, "resume_question_ratio": 71},
    ).status_code == 422
    assert authenticated_client.post(
        "/api/v1/interviews",
        json={**request_data, "resume_id": None},
    ).status_code == 422
    created = authenticated_client.post("/api/v1/interviews", json=request_data)
    assert created.status_code == 201
    assert created.json()["resume_id"] == resume_id
    assert created.json()["resume_question_ratio"] == 40
    session = test_db.scalar(
        select(InterviewSession).where(InterviewSession.id == created.json()["id"])
    )
    assert session is not None
    assert session.status == "created"

    def fail_question_generation(**kwargs):
        raise QuestionGenerationError("temporarily unavailable")

    monkeypatch.setattr(
        interview_service,
        "generate_questions",
        fail_question_generation,
    )
    failed_start = authenticated_client.post(
        f"/api/v1/interviews/{session.id}/start"
    )
    assert failed_start.status_code == 502
    test_db.expire_all()
    assert test_db.get(InterviewSession, session.id).status == "created"

    generation_options = {}

    def generate_with_resume(**kwargs):
        generation_options.update(kwargs)
        return QuestionGenerationOutput(
            questions=[
                GeneratedQuestion(
                    text="How would you design a reliable API?",
                    topic="APIs",
                    difficulty="medium",
                    expected_key_points=["Discuss error handling"],
                ),
                GeneratedQuestion(
                    text="How would you document a stable API contract?",
                    topic="APIs",
                    difficulty="medium",
                    expected_key_points=["Describe compatibility"],
                ),
                GeneratedQuestion(
                    text="How do you version API endpoints safely?",
                    topic="APIs",
                    difficulty="medium",
                    expected_key_points=["Explain versioning"],
                ),
                GeneratedQuestion(
                    text="Why did you choose FastAPI for Inventory API?",
                    topic="Inventory API",
                    difficulty="medium",
                    expected_key_points=["Explain framework trade-offs"],
                    source="resume",
                ),
                GeneratedQuestion(
                    text="How did Python help you build the Inventory API?",
                    topic="Python",
                    difficulty="medium",
                    expected_key_points=["Describe implementation details"],
                    source="resume",
                ),
            ]
        )

    monkeypatch.setattr(
        interview_service,
        "generate_questions",
        generate_with_resume,
    )
    started = authenticated_client.post(
        f"/api/v1/interviews/{session.id}/start"
    )
    assert started.status_code == 200
    assert generation_options["resume_question_ratio"] == 40
    assert generation_options["resume_profile"].name == "Alex Morgan"
    test_db.expire_all()
    assert test_db.get(InterviewSession, session.id).status == "in_progress"

    other_user = User(
        email="resume-session-other@example.test",
        full_name="Other Session User",
        hashed_password="unused",
    )
    test_db.add(other_user)
    test_db.commit()
    other_headers = {
        "Authorization": f"Bearer {create_access_token(str(other_user.id))}"
    }
    foreign_resume_session = client.post(
        "/api/v1/interviews",
        headers=other_headers,
        json=request_data,
    )
    assert foreign_resume_session.status_code == 404
