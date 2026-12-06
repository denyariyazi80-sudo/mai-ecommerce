import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.db import Base, get_db
from app.main import app
from app import models  # noqa: F401 — registers mapped tables


@pytest.fixture()
def client():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    TestingSessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    Base.metadata.create_all(bind=engine)

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


def test_register_and_login_buyer(client: TestClient):
    payload = {
        "email": "Buyer@Example.com",
        "full_name": "Buyer Example",
        "password": "strong-password-123",
    }
    registered = client.post("/api/v1/auth/register", json=payload)

    assert registered.status_code == 201
    data = registered.json()
    assert data["token_type"] == "bearer"
    assert data["user"]["email"] == "buyer@example.com"
    assert data["user"]["role"] == "buyer"
    assert "password" not in data["user"]
    assert data["access_token"]

    logged_in = client.post(
        "/api/v1/auth/login",
        json={"email": "buyer@example.com", "password": "strong-password-123"},
    )
    assert logged_in.status_code == 200
    assert logged_in.json()["user"]["id"] == data["user"]["id"]


def test_register_rejects_duplicate_email(client: TestClient):
    payload = {
        "email": "same@example.com",
        "full_name": "First Buyer",
        "password": "strong-password-123",
    }
    assert client.post("/api/v1/auth/register", json=payload).status_code == 201
    duplicate = client.post("/api/v1/auth/register", json=payload)
    assert duplicate.status_code == 409


def test_login_rejects_wrong_password(client: TestClient):
    client.post(
        "/api/v1/auth/register",
        json={
            "email": "buyer@example.com",
            "full_name": "Buyer Example",
            "password": "strong-password-123",
        },
    )
    response = client.post(
        "/api/v1/auth/login",
        json={"email": "buyer@example.com", "password": "wrong-password"},
    )
    assert response.status_code == 401



def test_authenticated_user_can_read_own_profile(client: TestClient):
    registered = client.post(
        "/api/v1/auth/register",
        json={
            "email": "profile-check@example.com",
            "full_name": "Profile Buyer",
            "password": "strong-password-123",
        },
    )
    token = registered.json()["access_token"]
    response = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 200
    assert response.json()["email"] == "profile-check@example.com"
    assert response.json()["role"] == "buyer"
