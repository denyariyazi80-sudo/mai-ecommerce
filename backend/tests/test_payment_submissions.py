from fastapi.testclient import TestClient

from app.db import get_db
from app.main import app
from app.models import Product, Store, User


def _create_order(client: TestClient, email: str, method: str = "bank_transfer"):
    registered = client.post("/api/v1/auth/register", json={
        "email": email, "full_name": "Transfer Buyer", "password": "strong-password-123",
    })
    token = registered.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    generator = app.dependency_overrides[get_db]()
    db = next(generator)
    try:
        store = Store(owner_user_id=registered.json()["user"]["id"], name="Transfer Store", slug=email.split("@")[0] + "-store")
        db.add(store)
        db.flush()
        product = Product(store_id=store.id, name="Transfer Product", slug=email.split("@")[0] + "-product", price_idr=45000, stock_quantity=5, status="active")
        db.add(product)
        db.commit()
        product_id = product.id
    finally:
        generator.close()
    client.post("/api/v1/cart/items", headers=headers, json={"product_id": product_id, "quantity": 1})
    order = client.post("/api/v1/checkout", headers=headers, json={
        "shipping_address": "Jl. Transfer No. 10, Bandung", "payment_method": method,
    }).json()
    return headers, order


def _create_admin(client: TestClient):
    registered = client.post("/api/v1/auth/register", json={
        "email": "bank-review-admin@example.com", "full_name": "Review Admin", "password": "strong-password-123",
    })
    generator = app.dependency_overrides[get_db]()
    db = next(generator)
    try:
        user = db.get(User, registered.json()["user"]["id"])
        user.role = "admin"
        db.commit()
    finally:
        generator.close()
    return {"Authorization": f"Bearer {registered.json()['access_token']}"}


def test_buyer_submits_manual_bank_transfer_and_admin_verifies_payment(client: TestClient):
    buyer_headers, order = _create_order(client, "bank-transfer-buyer@example.com")
    submit = client.post(f"/api/v1/orders/{order['order_number']}/payment-submission", headers=buyer_headers, json={
        "amount_idr": 45000, "payer_name": "Nama Pengirim", "transfer_reference": "TRX-123456",
    })
    assert submit.status_code == 201
    assert submit.json()["status"] == "pending_review"
    assert submit.json()["order_number"] == order["order_number"]

    admin_headers = _create_admin(client)
    queue = client.get("/api/v1/admin/payment-submissions", headers=admin_headers)
    assert queue.status_code == 200
    assert len(queue.json()) == 1
    reviewed = client.post(f"/api/v1/admin/payment-submissions/{submit.json()['id']}/review", headers=admin_headers, json={
        "action": "verify", "note": "Transfer cocok dengan mutasi rekening.",
    })
    assert reviewed.status_code == 200
    assert reviewed.json()["status"] == "verified"
    assert reviewed.json()["payment_status"] == "paid"


def test_manual_bank_transfer_rejects_wrong_amount_and_non_bank_orders(client: TestClient):
    buyer_headers, order = _create_order(client, "bank-transfer-amount@example.com")
    wrong_amount = client.post(f"/api/v1/orders/{order['order_number']}/payment-submission", headers=buyer_headers, json={
        "amount_idr": 44000, "payer_name": "Nama Pengirim", "transfer_reference": "TRX-123456",
    })
    assert wrong_amount.status_code == 422
    _, cod_order = _create_order(client, "cod-transfer@example.com", method="cod")
    rejected = client.post(f"/api/v1/orders/{cod_order['order_number']}/payment-submission", headers=buyer_headers, json={
        "amount_idr": 45000, "payer_name": "Nama Pengirim", "transfer_reference": "TRX-123456",
    })
    assert rejected.status_code == 404  # buyer cannot access another user's order
    own_cod_headers, own_cod_order = _create_order(client, "own-cod-transfer@example.com", method="cod")
    own_rejected = client.post(f"/api/v1/orders/{own_cod_order['order_number']}/payment-submission", headers=own_cod_headers, json={
        "amount_idr": 45000, "payer_name": "Nama Pengirim", "transfer_reference": "TRX-123456",
    })
    assert own_rejected.status_code == 409


def test_non_admin_cannot_review_payment_and_rejected_submission_can_be_resubmitted(client: TestClient):
    buyer_headers, order = _create_order(client, "bank-transfer-resubmit@example.com")
    submitted = client.post(f"/api/v1/orders/{order['order_number']}/payment-submission", headers=buyer_headers, json={
        "amount_idr": 45000, "payer_name": "Nama Pengirim", "transfer_reference": "TRX-OLD-123",
    }).json()
    assert client.get("/api/v1/admin/payment-submissions", headers=buyer_headers).status_code == 403
    admin_headers = _create_admin(client)
    rejected = client.post(f"/api/v1/admin/payment-submissions/{submitted['id']}/review", headers=admin_headers, json={
        "action": "reject", "note": "Referensi belum ditemukan.",
    })
    assert rejected.status_code == 200
    resubmitted = client.post(f"/api/v1/orders/{order['order_number']}/payment-submission", headers=buyer_headers, json={
        "amount_idr": 45000, "payer_name": "Nama Pengirim", "transfer_reference": "TRX-NEW-456",
    })
    assert resubmitted.status_code == 201
    assert resubmitted.json()["status"] == "pending_review"
