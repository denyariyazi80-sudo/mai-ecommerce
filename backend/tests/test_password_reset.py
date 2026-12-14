from app.security import verify_password
from app.core.config import settings


def test_forgot_password_returns_generic_response_for_unknown_email(client):
    response = client.post("/api/v1/auth/forgot-password", json={"email": "missing@example.com"})
    assert response.status_code == 200
    assert "development_token" not in response.json() or response.json()["development_token"] is None


def test_password_reset_token_is_single_use(client, monkeypatch):
    # Development-only token is intentionally exposed only in development mode.
    monkeypatch.setattr(settings, "app_env", "development")
    registered = client.post("/api/v1/auth/register", json={
        "email": "reset@example.com",
        "full_name": "Reset User",
        "phone": "081234567890",
        "password": "OriginalPass123",
    })
    assert registered.status_code == 201

    requested = client.post("/api/v1/auth/forgot-password", json={"email": "reset@example.com"})
    assert requested.status_code == 200
    token = requested.json()["development_token"]
    assert token

    reset = client.post("/api/v1/auth/reset-password", json={
        "token": token,
        "new_password": "NewPassword456",
    })
    assert reset.status_code == 200
    login = client.post("/api/v1/auth/login", json={
        "email": "reset@example.com",
        "password": "NewPassword456",
    })
    assert login.status_code == 200

    reused = client.post("/api/v1/auth/reset-password", json={
        "token": token,
        "new_password": "AnotherPassword789",
    })
    assert reused.status_code == 400


def test_invalid_reset_token_is_rejected(client):
    response = client.post("/api/v1/auth/reset-password", json={
        "token": "x" * 40,
        "new_password": "NewPassword456",
    })
    assert response.status_code == 400
