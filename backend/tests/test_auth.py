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
        "username": "buyer_example",
        "email": "Buyer@Example.com",
        "full_name": "Buyer Example",
        "password": "strong-password-123",
    }
    registered = client.post("/api/v1/auth/register", json=payload)

    assert registered.status_code == 201
    data = registered.json()
    assert data["token_type"] == "bearer"
    assert data["user"]["email"] == "buyer@example.com"
    assert data["user"]["username"] == "buyer_example"
    assert data["user"]["role"] == "buyer"
    assert "password" not in data["user"]
    assert data["access_token"]

    logged_in = client.post(
        "/api/v1/auth/login",
        json={"username": "buyer_example", "password": "strong-password-123"},
    )
    assert logged_in.status_code == 200
    assert logged_in.json()["user"]["id"] == data["user"]["id"]


def test_register_rejects_duplicate_email(client: TestClient):
    payload = {
        "username": "same_buyer",
        "email": "same@example.com",
        "full_name": "First Buyer",
        "password": "strong-password-123",
    }
    assert client.post("/api/v1/auth/register", json=payload).status_code == 201
    duplicate = client.post("/api/v1/auth/register", json=payload)
    assert duplicate.status_code == 409



def test_register_rejects_duplicate_username(client: TestClient):
    first = client.post("/api/v1/auth/register", json={
        "username": "same_name",
        "email": "first@example.com",
        "full_name": "First User",
        "password": "strong-password-123",
    })
    assert first.status_code == 201
    duplicate = client.post("/api/v1/auth/register", json={
        "username": "same_name",
        "email": "second@example.com",
        "full_name": "Second User",
        "password": "strong-password-123",
    })
    assert duplicate.status_code == 409


def test_login_rejects_wrong_password(client: TestClient):
    client.post(
        "/api/v1/auth/register",
        json={
            "username": "buyer_example",
            "email": "buyer@example.com",
            "full_name": "Buyer Example",
            "password": "strong-password-123",
        },
    )
    response = client.post(
        "/api/v1/auth/login",
        json={"username": "buyer_example", "password": "wrong-password"},
    )
    assert response.status_code == 401



def test_authenticated_user_can_read_own_profile(client: TestClient):
    registered = client.post(
        "/api/v1/auth/register",
        json={
            "username": "profile_check",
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


def test_seller_registration_creates_pending_application_and_legal_profile(client: TestClient):
    payload = {
        "username": "seller_example",
        "email": "seller@example.com",
        "full_name": "Seller Example",
        "password": "strong-password-123",
        "phone": "+6281234567890",
        "account_type": "seller",
        "business_name": "Usaha Seller",
        "store_name": "Toko Seller",
        "product_categories": ["Fashion"],
        "nib_number": "1234567890123",
        "business_entity_type": "perorangan",
        "kbli_code": "47711",
        "business_address": "Jl. Contoh Nomor 10, Bandung",
    }

    registered = client.post("/api/v1/auth/register", json=payload)

    assert registered.status_code == 201
    data = registered.json()
    assert data["user"]["role"] == "buyer"
    headers = {"Authorization": f"Bearer {data['access_token']}"}

    application = client.get("/api/v1/seller/applications/me", headers=headers)
    assert application.status_code == 200
    assert application.json()["status"] == "pending"
    assert application.json()["store_name"] == "Toko Seller"

    legal_profile = client.get("/api/v1/seller/legal-profile", headers=headers)
    assert legal_profile.status_code == 200
    assert legal_profile.json()["nib_number"] == "1234567890123"
    assert legal_profile.json()["legal_status"] == "pending_review"

    store = client.post(
        "/api/v1/seller/stores",
        headers=headers,
        json={"name": "Toko Seller", "slug": "toko-seller", "description": ""},
    )
    assert store.status_code == 403


def test_seller_registration_rejects_incomplete_legal_data(client: TestClient):
    response = client.post(
        "/api/v1/auth/register",
        json={
            "username": "incomplete_seller",
            "email": "incomplete-seller@example.com",
            "full_name": "Incomplete Seller",
            "password": "strong-password-123",
            "account_type": "seller",
            "business_name": "Usaha Seller",
            "store_name": "Toko Seller",
            "product_categories": ["Fashion"],
        },
    )

    assert response.status_code == 422

