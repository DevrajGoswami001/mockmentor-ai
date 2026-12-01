"""HTTP rate and request-size limit tests."""

from fastapi.testclient import TestClient

from app.core.config import get_settings


def test_signup_rate_limit_has_consistent_error_response(client: TestClient) -> None:
    """The sixth signup request in a minute is rejected with a safe 429."""
    payload = {
        "email": "rate-limit@example.test",
        "full_name": "Rate Limit",
        "password": "valid-password",
    }
    for _ in range(5):
        response = client.post("/api/v1/auth/signup", json=payload)
        assert response.status_code in {201, 409}

    limited = client.post("/api/v1/auth/signup", json=payload)
    assert limited.status_code == 429
    assert limited.json() == {
        "error": {
            "code": "RATE_LIMITED",
            "message": "Too many requests. Please try again later.",
        }
    }


def test_transcription_rejects_oversized_request_before_parsing(
    client: TestClient,
) -> None:
    """The request-body cap applies before multipart parsing or authentication."""
    max_bytes = get_settings().MAX_AUDIO_SIZE_MB * 1024 * 1024 + 1024 * 1024
    response = client.post(
        "/api/v1/transcribe",
        content=b"",
        headers={"Content-Length": str(max_bytes + 1)},
    )
    assert response.status_code == 413
    assert response.json()["error"]["code"] == "REQUEST_TOO_LARGE"
