from fastapi.testclient import TestClient
from sqlalchemy import select

from app.db import get_db
from app.main import app
from app.models import Product, Store, User
from app.marketplace_ledger_models import MarketplaceLedgerEntry
from app.refund_models import MarketplaceLedgerAdjustment, RefundRequest
from app.wallet_models import SellerWalletAccount


def _order(client: TestClient, email: str):
    registered = client.post("/api/v1/auth/register", json={
        "email": email, "full_name": "Refund Buyer", "password": "strong-password-123",
    })
    headers = {"Authorization": f"Bearer {registered.json()['access_token']}"}
    gen = app.dependency_overrides[get_db]()
    db = next(gen)
    try:
        store = Store(owner_user_id=registered.json()["user"]["id"], name="Refund Store",
                      slug=email.split("@")[0] + "-store")
        db.add(store)
        db.flush()
        product = Product(store_id=store.id, name="Refund Item", slug=email.split("@")[0] + "-item",
                          price_idr=45000, stock_quantity=5, status="active")
        db.add(product)
        db.commit()
        product_id = product.id
    finally:
        gen.close()
    client.post("/api/v1/cart/items", headers=headers, json={"product_id": product_id, "quantity": 1})
    order = client.post("/api/v1/checkout", headers=headers, json={
        "shipping_address": "Bandung, Jawa Barat", "payment_method": "bank_transfer",
    }).json()
    return headers, order


def _admin(client: TestClient, email: str):
    result = client.post("/api/v1/auth/register", json={
        "email": email, "full_name": "Refund Admin", "password": "strong-password-123",
    })
    gen = app.dependency_overrides[get_db]()
    db = next(gen)
    try:
        db.get(User, result.json()["user"]["id"]).role = "admin"
        db.commit()
    finally:
        gen.close()
    return {"Authorization": f"Bearer {result.json()['access_token']}"}


def _mark_paid(client: TestClient, buyer_headers, order):
    submitted = client.post(f"/api/v1/orders/{order['order_number']}/payment-submission",
        headers=buyer_headers, json={"amount_idr": 45000, "payer_name": "Buyer",
                                     "transfer_reference": "BANK-REF-1234"})
    assert submitted.status_code == 201
    admin_headers = _admin(client, "admin-" + order["order_number"].lower() + "@example.com")
    reviewed = client.post(f"/api/v1/admin/payment-submissions/{submitted.json()['id']}/review",
        headers=admin_headers, json={"action": "verify", "note": "Mutasi cocok"})
    assert reviewed.status_code == 200
    return admin_headers


def test_refund_requires_paid_order_and_admin_confirmation_reverses_held_ledger(client: TestClient):
    buyer_headers, order = _order(client, "refund-buyer-1@example.com")
    denied = client.post(f"/api/v1/orders/{order['order_number']}/refund-requests",
                         headers=buyer_headers, json={"reason": "Saya ingin membatalkan pesanan ini"})
    assert denied.status_code == 409

    admin_headers = _mark_paid(client, buyer_headers, order)
    created = client.post(f"/api/v1/orders/{order['order_number']}/refund-requests",
                          headers=buyer_headers, json={"reason": "Barang tidak jadi saya perlukan"})
    assert created.status_code == 201
    approved = client.post(f"/api/v1/admin/refund-requests/{created.json()['id']}/approve",
                           headers=admin_headers, json={"note": "Permohonan disetujui"})
    assert approved.json()["status"] == "approved_pending_provider"

    confirmed = client.post(f"/api/v1/admin/refund-requests/{created.json()['id']}/confirm-refunded",
        headers=admin_headers, json={"refund_reference": "MANUAL-REF-123", "note": "Dana telah dikirim kembali"})
    assert confirmed.status_code == 200
    assert confirmed.json()["status"] == "refunded"
    gen = app.dependency_overrides[get_db]()
    db = next(gen)
    try:
        ledger = db.scalar(select(MarketplaceLedgerEntry))
        wallet = db.scalar(select(SellerWalletAccount))
        adjustment = db.scalar(select(MarketplaceLedgerAdjustment))
        assert ledger.settlement_status == "reversed"
        assert wallet.pending_balance_idr == 0
        assert adjustment.seller_net_reversal_idr == -ledger.seller_net_idr
    finally:
        gen.close()
    duplicate = client.post(f"/api/v1/admin/refund-requests/{created.json()['id']}/confirm-refunded",
        headers=admin_headers, json={"refund_reference": "MANUAL-REF-123", "note": "Konfirmasi ulang"})
    assert duplicate.status_code == 409


def test_refund_endpoints_are_private_and_admin_only(client: TestClient):
    buyer_headers, order = _order(client, "refund-buyer-2@example.com")
    assert client.get("/api/v1/admin/refund-requests", headers=buyer_headers).status_code == 403
    assert client.get(f"/api/v1/orders/{order['order_number']}/refund-requests",
                      headers=buyer_headers).status_code == 200


def test_refund_restores_recovery_offset_for_held_sale(client: TestClient):
    buyer_headers, order = _order(client, "refund-offset-buyer@example.com")
    gen = app.dependency_overrides[get_db]()
    db = next(gen)
    try:
        buyer_id = int(buyer_headers["Authorization"].split(".")[0].split()[-1]) if False else None
        # The fixture store is owned by the buyer account; seed a prior recovery
        # obligation before the verified payment credits the seller wallet.
        import jwt
        from app.core.config import settings
        token = buyer_headers["Authorization"].split(" ", 1)[1]
        buyer_id = int(jwt.decode(token, settings.secret_key, algorithms=[settings.algorithm])["sub"])
        wallet = SellerWalletAccount(user_id=buyer_id, recovery_due_balance_idr=10_000)
        db.add(wallet)
        db.commit()
    finally:
        gen.close()

    admin_headers = _mark_paid(client, buyer_headers, order)
    created = client.post(f"/api/v1/orders/{order['order_number']}/refund-requests",
                          headers=buyer_headers, json={"reason": "Pengembalian dana"})
    assert created.status_code == 201
    approved = client.post(f"/api/v1/admin/refund-requests/{created.json()['id']}/approve",
                           headers=admin_headers, json={"note": "Disetujui"})
    assert approved.status_code == 200
    confirmed = client.post(
        f"/api/v1/admin/refund-requests/{created.json()['id']}/confirm-refunded",
        headers=admin_headers,
        json={"refund_reference": "OFFSET-REF-1", "note": "Dana dikembalikan"},
    )
    assert confirmed.status_code == 200

    gen = app.dependency_overrides[get_db]()
    db = next(gen)
    try:
        wallet = db.scalar(select(SellerWalletAccount).where(SellerWalletAccount.user_id == buyer_id))
        assert wallet.pending_balance_idr == 0
        assert wallet.recovery_due_balance_idr == 10_000
    finally:
        gen.close()
