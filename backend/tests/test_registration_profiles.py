import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.db import Base, get_db
from app.main import app
from app import models  # noqa: F401


@pytest.fixture()
def client():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    testing_session = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    Base.metadata.create_all(bind=engine)

    def override_get_db():
        db = testing_session()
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


def test_buyer_registration_accepts_profile_without_business_legal_data(client: TestClient):
    response = client.post("/api/v1/auth/register", json={
        "email": "buyer-profile@example.com",
        "full_name": "Buyer Profile",
        "phone": "+6281234567890",
        "birth_date": "1997-03-12",
        "gender": "female",
        "account_type": "buyer",
        "password": "strong-password-123",
    })
    assert response.status_code == 201
    user = response.json()["user"]
    assert user["role"] == "buyer"
    assert user["phone"] == "+6281234567890"
    assert user["birth_date"] == "1997-03-12"


def test_seller_registration_creates_pending_application_and_nib_profile(client: TestClient):
    response = client.post("/api/v1/auth/register", json={
        "email": "seller-profile@example.com",
        "full_name": "Seller Profile",
        "phone": "+6281234567891",
        "birth_date": "1990-03-12",
        "gender": "prefer_not_to_say",
        "account_type": "seller",
        "password": "strong-password-123",
        "business_name": "PT Seller Nusantara",
        "store_name": "Toko Nusantara",
        "product_categories": ["Fashion", "Aksesori"],
        "nib_number": "1234567890123",
        "business_entity_type": "pt",
        "kbli_code": "47711",
        "business_address": "Jl. Contoh Nomor 10, Bandung",
        "mall_opt_in": True,
        "homepage_ads_opt_in": True,
        "game_promotion_opt_in": True,
        "event_interests": ["bazaar", "live_shopping"],
    })
    assert response.status_code == 201
    token = response.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    application = client.get("/api/v1/seller/applications/me", headers=headers)
    assert application.status_code == 200
    assert application.json()["store_name"] == "Toko Nusantara"
    assert application.json()["product_categories"] == "Fashion, Aksesori"
    assert application.json()["mall_opt_in"] is True
    assert application.json()["homepage_ads_opt_in"] is True
    assert application.json()["game_promotion_opt_in"] is True
    assert application.json()["event_interests"] == "bazaar, live_shopping"

    legal = client.get("/api/v1/seller/legal-profile", headers=headers)
    assert legal.status_code == 200
    assert legal.json()["nib_number"] == "1234567890123"


def test_seller_registration_requires_nib_store_and_product_category(client: TestClient):
    response = client.post("/api/v1/auth/register", json={
        "email": "seller-incomplete@example.com",
        "full_name": "Seller Incomplete",
        "phone": "+6281234567892",
        "birth_date": "1990-03-12",
        "gender": "male",
        "account_type": "seller",
        "password": "strong-password-123",
    })
    assert response.status_code == 422



def test_buyer_cannot_change_seller_program_preferences(client: TestClient):
    response = client.post("/api/v1/auth/register", json={
        "email": "buyer-programs@example.com",
        "full_name": "Buyer Programs",
        "phone": "+6281234567893",
        "birth_date": "1996-03-12",
        "gender": "prefer_not_to_say",
        "account_type": "buyer",
        "password": "strong-password-123",
    })
    token = response.json()["access_token"]
    update = client.put(
        "/api/v1/seller/program-preferences",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "mall_opt_in": True,
            "homepage_ads_opt_in": True,
            "game_promotion_opt_in": True,
            "event_interests": ["bazaar"],
        },
    )
    assert update.status_code == 403


def test_buyer_cannot_view_admin_seller_program_interests(client: TestClient):
    response = client.post("/api/v1/auth/register", json={
        "email": "buyer-admin-programs@example.com",
        "full_name": "Buyer Admin Programs",
        "phone": "+6281234567894",
        "birth_date": "1996-03-12",
        "gender": "prefer_not_to_say",
        "account_type": "buyer",
        "password": "strong-password-123",
    })
    token = response.json()["access_token"]
    result = client.get(
        "/api/v1/admin/seller-program-interests",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert result.status_code == 403
