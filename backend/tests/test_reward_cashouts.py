from cryptography.fernet import Fernet
from fastapi.testclient import TestClient

from app.core.config import settings
from app.db import get_db
from app.main import app
from app.models import User
from app.reward_models import BuyerPointLedgerEntry


def _register(client: TestClient, email: str):
    response = client.post("/api/v1/auth/register", json={
        "email": email, "full_name": "Cashout Test", "password": "strong-password-123",
    })
    assert response.status_code == 201
    return response.json()


def _db_session():
    generator = app.dependency_overrides[get_db]()
    return generator, next(generator)


def test_buyer_cashout_reserves_points_and_admin_can_complete_transfer(client: TestClient, monkeypatch):
    monkeypatch.setattr(settings, "bank_account_encryption_key", Fernet.generate_key().decode())
    buyer = _register(client, "cashout-buyer@example.com")
    buyer_headers = {"Authorization": f"Bearer {buyer['access_token']}"}
    generator, db = _db_session()
    try:
        db.add(BuyerPointLedgerEntry(
            user_id=buyer["user"]["id"], points=120000, entry_type="earned",
            source_type="test_seed", source_id="cashout-seed", description="Test balance",
        ))
        db.commit()
    finally:
        generator.close()

    created = client.post("/api/v1/rewards/cashouts", headers=buyer_headers, json={
        "bank_name": "BCA", "account_holder_name": "Cashout Test", "account_number": "1234567890",
    })
    assert created.status_code == 201
    assert created.json()["net_amount_idr"] == 10000
    assert created.json()["masked_account_number"].endswith("7890")
    assert "1234567890" not in str(created.json())
    assert client.get("/api/v1/rewards/me", headers=buyer_headers).json()["balance_points"] == 0

    admin = _register(client, "cashout-admin@example.com")
    generator, db = _db_session()
    try:
        account = db.query(User).filter(User.id == admin["user"]["id"]).one()
        account.role = "admin"
        db.commit()
    finally:
        generator.close()
    admin_headers = {"Authorization": f"Bearer {admin['access_token']}"}

    cashout_id = created.json()["id"]
    assert client.get(f"/api/v1/rewards/admin/cashouts/{cashout_id}/bank-account", headers=admin_headers).status_code == 409
    approved = client.post(
        f"/api/v1/rewards/admin/cashouts/{cashout_id}/approve",
        headers=admin_headers, json={"note": "Data rekening diverifikasi"},
    )
    assert approved.status_code == 200
    revealed = client.get(
        f"/api/v1/rewards/admin/cashouts/{cashout_id}/bank-account", headers=admin_headers,
    )
    assert revealed.status_code == 200
    assert revealed.json()["account_number"] == "1234567890"
    paid = client.post(
        f"/api/v1/rewards/admin/cashouts/{cashout_id}/mark-paid",
        headers=admin_headers, json={"transfer_reference": "TRF-TEST-001", "note": "Sudah ditransfer"},
    )
    assert paid.status_code == 200
    assert paid.json()["status"] == "paid"
    history = client.get("/api/v1/rewards/cashouts/me", headers=buyer_headers)
    assert history.status_code == 200
    assert history.json()[0]["status"] == "paid"


def test_rejected_cashout_returns_reserved_points(client: TestClient, monkeypatch):
    monkeypatch.setattr(settings, "bank_account_encryption_key", Fernet.generate_key().decode())
    buyer = _register(client, "cashout-reject@example.com")
    headers = {"Authorization": f"Bearer {buyer['access_token']}"}
    generator, db = _db_session()
    try:
        db.add(BuyerPointLedgerEntry(
            user_id=buyer["user"]["id"], points=120000, entry_type="earned",
            source_type="test_seed", source_id="cashout-reject-seed", description="Test balance",
        ))
        db.commit()
    finally:
        generator.close()

    created = client.post("/api/v1/rewards/cashouts", headers=headers, json={
        "bank_name": "Mandiri", "account_holder_name": "Cashout Test", "account_number": "9876543210",
    })
    assert created.status_code == 201
    admin = _register(client, "cashout-reject-admin@example.com")
    generator, db = _db_session()
    try:
        account = db.query(User).filter(User.id == admin["user"]["id"]).one()
        account.role = "admin"
        db.commit()
    finally:
        generator.close()
    admin_headers = {"Authorization": f"Bearer {admin['access_token']}"}
    rejected = client.post(
        f"/api/v1/rewards/admin/cashouts/{created.json()['id']}/reject",
        headers=admin_headers, json={"note": "Nama rekening tidak sesuai"},
    )
    assert rejected.status_code == 200
    assert rejected.json()["status"] == "rejected"
    assert client.get("/api/v1/rewards/me", headers=headers).json()["balance_points"] == 120000


def test_seller_can_use_buyer_reward_cashout(client: TestClient, monkeypatch):
    monkeypatch.setattr(settings, "bank_account_encryption_key", Fernet.generate_key().decode())
    seller = _register(client, "cashout-seller@example.com")
    headers = {"Authorization": f"Bearer {seller['access_token']}"}
    generator, db = _db_session()
    try:
        account = db.query(User).filter(User.id == seller["user"]["id"]).one()
        account.role = "seller"
        db.add(BuyerPointLedgerEntry(
            user_id=account.id, points=120000, entry_type="earned",
            source_type="test_seed", source_id="seller-cashout-seed", description="Seller buyer-reward balance",
        ))
        db.commit()
    finally:
        generator.close()

    created = client.post("/api/v1/rewards/cashouts", headers=headers, json={
        "bank_name": "BCA", "account_holder_name": "Cashout Test", "account_number": "1234567890",
    })
    assert created.status_code == 201
    assert created.json()["net_amount_idr"] == 10000
    assert client.get("/api/v1/rewards/me", headers=headers).json()["balance_points"] == 0
