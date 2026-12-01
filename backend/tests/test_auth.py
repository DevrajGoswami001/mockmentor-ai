"""Authentication endpoint tests."""

from fastapi.testclient import TestClient


def test_signup_and_login_return_token_without_password_data(client: TestClient) -> None:
    """Signup normalizes email and login returns a usable bearer token."""
    signup = client.post(
        "/api/v1/auth/signup",
        json={
            "email": "  PERSON@example.test ",
            "full_name": "Test Person",
            "password": "valid-password",
        },
    )
    assert signup.status_code == 201
    assert signup.json()["email"] == "person@example.test"
    assert "hashed_password" not in signup.json()

    login = client.post(
        "/api/v1/auth/login",
        json={"email": "person@example.test", "password": "valid-password"},
    )
    assert login.status_code == 200
    assert login.json()["token_type"] == "bearer"
    assert login.json()["access_token"]

    me = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {login.json()['access_token']}"},
    )
    assert me.status_code == 200
    assert me.json()["full_name"] == "Test Person"
    assert "hashed_password" not in me.json()


def test_signup_duplicate_and_invalid_credentials_use_error_envelope(
    client: TestClient,
) -> None:
    """Duplicate accounts and rejected credentials return safe API errors."""
    payload = {
        "email": "duplicate@example.test",
        "full_name": "Duplicate User",
        "password": "valid-password",
    }
    assert client.post("/api/v1/auth/signup", json=payload).status_code == 201

    duplicate = client.post("/api/v1/auth/signup", json=payload)
    assert duplicate.status_code == 409
    assert duplicate.json()["error"]["code"] == "CONFLICT"

    invalid_login = client.post(
        "/api/v1/auth/login",
        json={"email": payload["email"], "password": "wrong-password"},
    )
    assert invalid_login.status_code == 401
    assert invalid_login.json() == {
        "error": {
            "code": "UNAUTHORIZED",
            "message": "Invalid email or password",
        }
    }

    invalid_signup = client.post(
        "/api/v1/auth/signup",
        json={"email": "new@example.test", "full_name": "Short", "password": "short"},
    )
    assert invalid_signup.status_code == 422
    assert invalid_signup.json()["error"]["code"] == "VALIDATION_ERROR"
    assert "input" not in invalid_signup.text


def test_me_rejects_missing_and_invalid_tokens(client: TestClient) -> None:
    """The protected current-user endpoint returns 401 without a valid token."""
    assert client.get("/api/v1/auth/me").status_code == 401
    invalid = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": "Bearer not-a-token"},
    )
    assert invalid.status_code == 401
    assert invalid.json()["error"]["code"] == "UNAUTHORIZED"
