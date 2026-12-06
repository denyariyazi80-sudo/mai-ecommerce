from cryptography.fernet import Fernet
from fastapi.testclient import TestClient

from app.core.config import settings
from app.payout_bank_security import decrypt_account_number, encrypt_account_number
from app.payout_bank_models import SellerPayoutBankAccount


def register(client: TestClient, email: str) -> str:
    response = client.post(
        "/api/v1/auth/register",
        json={"email": email, "full_name": "Bank Seller", "password": "strong-password-123"},
    )
    assert response.status_code == 201
    return response.json()["access_token"]


def test_bank_account_encryption_round_trip(monkeypatch):
    monkeypatch.setattr(settings, "bank_account_encryption_key", Fernet.generate_key().decode())
    ciphertext = encrypt_account_number("123456789012")
    assert ciphertext != "123456789012"
    assert decrypt_account_number(ciphertext) == "123456789012"


def test_buyer_cannot_submit_payout_bank_account(client: TestClient, monkeypatch):
    monkeypatch.setattr(settings, "bank_account_encryption_key", Fernet.generate_key().decode())
    token = register(client, "buyer-bank@example.com")
    response = client.post(
        "/api/v1/seller/payout-bank-account",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "bank_code": "BCA",
            "bank_name": "Bank Central Asia",
            "account_holder_name": "Buyer Name",
            "account_number": "123456789012",
        },
    )
    assert response.status_code == 403


def test_seller_bank_account_is_encrypted_and_masked(client: TestClient, monkeypatch):
    monkeypatch.setattr(settings, "bank_account_encryption_key", Fernet.generate_key().decode())
    token = register(client, "seller-bank@example.com")
    headers = {"Authorization": f"Bearer {token}"}
    from app.db import get_db
    from app.main import app
    from app.models import User

    db_generator = app.dependency_overrides[get_db]()
    db = next(db_generator)
    user = db.query(User).filter(User.email == "seller-bank@example.com").one()
    user.role = "seller"
    db.commit()
    try:
        response = client.post(
            "/api/v1/seller/payout-bank-account",
            headers=headers,
            json={
                "bank_code": "BCA",
                "bank_name": "Bank Central Asia",
                "account_holder_name": "Seller Name",
                "account_number": "123456789012",
            },
        )
        assert response.status_code == 201
        body = response.json()
        assert body["masked_account_number"].endswith("9012")
        assert "123456789012" not in response.text
        assert "account_number_encrypted" not in body
        assert body["verification_status"] == "pending_review"
        saved = db.query(SellerPayoutBankAccount).filter(
            SellerPayoutBankAccount.user_id == user.id
        ).one()
        assert saved.account_number_encrypted != "123456789012"
        assert decrypt_account_number(saved.account_number_encrypted) == "123456789012"
        viewed = client.get("/api/v1/seller/payout-bank-account", headers=headers)
        assert viewed.status_code == 200
        assert viewed.json()["masked_account_number"] == body["masked_account_number"]
        duplicate = client.post(
            "/api/v1/seller/payout-bank-account",
            headers=headers,
            json={
                "bank_code": "BCA",
                "bank_name": "Bank Central Asia",
                "account_holder_name": "Seller Name",
                "account_number": "123456789012",
            },
        )
        assert duplicate.status_code == 409
    finally:
        try:
            next(db_generator)
        except StopIteration:
            pass


def test_missing_encryption_key_fails_closed(client: TestClient, monkeypatch):
    monkeypatch.setattr(settings, "bank_account_encryption_key", None)
    token = register(client, "seller-no-key@example.com")
    from app.db import get_db
    from app.main import app
    from app.models import User

    db_generator = app.dependency_overrides[get_db]()
    db = next(db_generator)
    user = db.query(User).filter(User.email == "seller-no-key@example.com").one()
    user.role = "seller"
    db.commit()
    db.close()
    try:
        response = client.post(
            "/api/v1/seller/payout-bank-account",
            headers={"Authorization": f"Bearer {token}"},
            json={
                "bank_code": "BCA",
                "bank_name": "Bank Central Asia",
                "account_holder_name": "Seller Name",
                "account_number": "123456789012",
            },
        )
        assert response.status_code == 503
    finally:
        try:
            next(db_generator)
        except StopIteration:
            pass



def test_admin_can_review_bank_account_but_buyer_cannot(client: TestClient, monkeypatch):
    monkeypatch.setattr(settings, "bank_account_encryption_key", Fernet.generate_key().decode())
    seller_token = register(client, "seller-review@example.com")
    admin_token = register(client, "admin-review@example.com")
    from app.db import get_db
    from app.main import app
    from app.models import User

    db_generator = app.dependency_overrides[get_db]()
    db = next(db_generator)
    seller = db.query(User).filter(User.email == "seller-review@example.com").one()
    admin = db.query(User).filter(User.email == "admin-review@example.com").one()
    seller.role = "seller"
    admin.role = "admin"
    db.commit()
    try:
        created = client.post(
            "/api/v1/seller/payout-bank-account",
            headers={"Authorization": f"Bearer {seller_token}"},
            json={
                "bank_code": "BRI",
                "bank_name": "Bank Rakyat Indonesia",
                "account_holder_name": "Seller Review",
                "account_number": "987654321012",
            },
        )
        assert created.status_code == 201
        account_id = created.json()["id"]

        buyer_response = client.get(
            "/api/v1/admin/payout-bank-accounts",
            headers={"Authorization": f"Bearer {seller_token}"},
        )
        assert buyer_response.status_code == 403

        admin_headers = {"Authorization": f"Bearer {admin_token}"}
        listing = client.get("/api/v1/admin/payout-bank-accounts", headers=admin_headers)
        assert listing.status_code == 200
        assert listing.json()[0]["masked_account_number"].endswith("1012")

        verified = client.post(
            f"/api/v1/admin/payout-bank-accounts/{account_id}/verify",
            headers=admin_headers,
            json={"note": "Data rekening telah diperiksa melalui prosedur verifikasi internal."},
        )
        assert verified.status_code == 200
        assert verified.json()["verification_status"] == "verified"
    finally:
        try:
            next(db_generator)
        except StopIteration:
            pass
