from fastapi.testclient import TestClient

from app.db import get_db
from app.main import app
from app.models import User
from app.payout_bank_models import SellerPayoutBankAccount
from app.wallet_models import SellerWalletAccount, SellerWalletLedgerEntry


def register(client: TestClient, email: str) -> str:
    response = client.post(
        "/api/v1/auth/register",
        json={"email": email, "full_name": "Wallet Test", "password": "strong-password-123"},
    )
    assert response.status_code == 201
    return response.json()["access_token"]


def prepare_seller(
    client: TestClient,
    email: str,
    available: int = 0,
    bank_status: str = "verified",
) -> tuple[str, int]:
    token = register(client, email)
    generator = app.dependency_overrides[get_db]()
    db = next(generator)
    user = db.query(User).filter(User.email == email).one()
    user.role = "seller"
    db.flush()
    bank = SellerPayoutBankAccount(
        user_id=user.id,
        bank_code="BCA",
        bank_name="Bank Central Asia",
        account_holder_name="Seller Test",
        account_number_encrypted="test-ciphertext",
        account_number_last4="1234",
        verification_status=bank_status,
    )
    wallet = SellerWalletAccount(
        user_id=user.id,
        available_balance_idr=available,
        pending_balance_idr=0,
        reserved_balance_idr=0,
    )
    db.add_all([bank, wallet])
    db.flush()
    if available:
        db.add(
            SellerWalletLedgerEntry(
                wallet_account_id=wallet.id,
                seller_user_id=user.id,
                entry_type="sale_available",
                balance_bucket="available",
                amount_idr=available,
                source_type="test_payment_capture",
                source_id=f"test-{user.id}",
                idempotency_key=f"test-wallet-credit-{user.id}",
                description="Saldo uji dari pembayaran terkonfirmasi",
            )
        )
    db.commit()
    user_id = user.id
    try:
        next(generator)
    except StopIteration:
        pass
    return token, user_id


def prepare_admin(client: TestClient, email: str) -> str:
    token = register(client, email)
    generator = app.dependency_overrides[get_db]()
    db = next(generator)
    user = db.query(User).filter(User.email == email).one()
    user.role = "admin"
    db.commit()
    try:
        next(generator)
    except StopIteration:
        pass
    return token


def test_new_seller_wallet_starts_at_zero(client: TestClient):
    token, _ = prepare_seller(client, "wallet-zero@example.com")
    response = client.get(
        "/api/v1/seller/wallet",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 200
    assert response.json()["available_balance_idr"] == 0
    assert response.json()["pending_balance_idr"] == 0
    assert response.json()["reserved_balance_idr"] == 0
    assert response.json()["payout_available"] is False


def test_payout_requires_verified_bank_account(client: TestClient):
    token, _ = prepare_seller(client, "wallet-unverified@example.com", 100_000, "pending_review")
    response = client.post(
        "/api/v1/seller/payout-requests",
        headers={
            "Authorization": f"Bearer {token}",
            "Idempotency-Key": "wallet-unverified-payout-001",
        },
        json={"amount_idr": 25_000},
    )
    assert response.status_code == 409


def test_payout_request_holds_available_balance_and_is_idempotent(client: TestClient):
    token, _ = prepare_seller(client, "wallet-hold@example.com", 100_000)
    headers = {
        "Authorization": f"Bearer {token}",
        "Idempotency-Key": "wallet-hold-payout-request-001",
    }
    first = client.post(
        "/api/v1/seller/payout-requests",
        headers=headers,
        json={"amount_idr": 50_000, "seller_note": "Pencairan hasil penjualan"},
    )
    assert first.status_code == 201
    assert first.json()["status"] == "pending_review"
    assert first.json()["masked_account_number"].endswith("1234")

    repeated = client.post(
        "/api/v1/seller/payout-requests",
        headers=headers,
        json={"amount_idr": 50_000, "seller_note": "Pencairan hasil penjualan"},
    )
    assert repeated.status_code == 201
    assert repeated.json()["id"] == first.json()["id"]

    wallet = client.get(
        "/api/v1/seller/wallet",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert wallet.json()["available_balance_idr"] == 50_000
    assert wallet.json()["reserved_balance_idr"] == 50_000

    ledger = client.get(
        "/api/v1/seller/wallet/ledger",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert ledger.status_code == 200
    assert len([row for row in ledger.json() if row["entry_type"] == "payout_hold"]) == 1


def test_rejected_payout_releases_reserved_balance(client: TestClient):
    seller_token, _ = prepare_seller(client, "wallet-release@example.com", 80_000)
    admin_token = prepare_admin(client, "wallet-release-admin@example.com")
    created = client.post(
        "/api/v1/seller/payout-requests",
        headers={
            "Authorization": f"Bearer {seller_token}",
            "Idempotency-Key": "wallet-release-payout-request-001",
        },
        json={"amount_idr": 30_000},
    )
    assert created.status_code == 201

    rejected = client.post(
        f"/api/v1/admin/payout-requests/{created.json()['id']}/reject",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"note": "Data pendukung belum sesuai."},
    )
    assert rejected.status_code == 200
    assert rejected.json()["status"] == "rejected"

    wallet = client.get(
        "/api/v1/seller/wallet",
        headers={"Authorization": f"Bearer {seller_token}"},
    )
    assert wallet.json()["available_balance_idr"] == 80_000
    assert wallet.json()["reserved_balance_idr"] == 0


def test_approved_payout_is_waiting_for_provider_not_marked_paid(client: TestClient):
    seller_token, _ = prepare_seller(client, "wallet-approve@example.com", 60_000)
    admin_token = prepare_admin(client, "wallet-approve-admin@example.com")
    created = client.post(
        "/api/v1/seller/payout-requests",
        headers={
            "Authorization": f"Bearer {seller_token}",
            "Idempotency-Key": "wallet-approve-payout-request-001",
        },
        json={"amount_idr": 25_000},
    )
    approved = client.post(
        f"/api/v1/admin/payout-requests/{created.json()['id']}/approve",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"note": "Permintaan disetujui untuk diteruskan ke mitra pembayaran."},
    )
    assert approved.status_code == 200
    assert approved.json()["status"] == "approved_pending_provider"
    assert approved.json()["status"] != "paid"


def test_payout_rejects_insufficient_balance_and_below_minimum(client: TestClient):
    token, _ = prepare_seller(client, "wallet-insufficient@example.com", 10_000)
    headers = {
        "Authorization": f"Bearer {token}",
        "Idempotency-Key": "wallet-insufficient-payout-001",
    }
    insufficient = client.post(
        "/api/v1/seller/payout-requests",
        headers=headers,
        json={"amount_idr": 25_000},
    )
    assert insufficient.status_code == 409

    below_minimum = client.post(
        "/api/v1/seller/payout-requests",
        headers={
            "Authorization": f"Bearer {token}",
            "Idempotency-Key": "wallet-below-minimum-payout-001",
        },
        json={"amount_idr": 20_000},
    )
    assert below_minimum.status_code == 422
