from fastapi.testclient import TestClient

from app.db import get_db
from app.main import app
from app.models import Product, SellerOrder, Store, User


def _create_order(client: TestClient, email: str):
    registered = client.post("/api/v1/auth/register", json={
        "email": email, "full_name": "Case Buyer", "password": "strong-password-123",
    })
    headers = {"Authorization": f"Bearer {registered.json()['access_token']}"}
    gen = app.dependency_overrides[get_db]()
    db = next(gen)
    try:
        store = Store(owner_user_id=registered.json()["user"]["id"], name="Case Store",
                      slug=email.split("@")[0] + "-store")
        db.add(store)
        db.flush()
        product = Product(store_id=store.id, name="Case Product", slug=email.split("@")[0] + "-product",
                          price_idr=50000, stock_quantity=5, status="active")
        db.add(product)
        db.commit()
        product_id = product.id
    finally:
        gen.close()
    client.post("/api/v1/cart/items", headers=headers, json={"product_id": product_id, "quantity": 1})
    order = client.post("/api/v1/checkout", headers=headers, json={
        "shipping_address": "Bandung, Jawa Barat", "payment_method": "bank_transfer",
    }).json()
    gen = app.dependency_overrides[get_db]()
    db = next(gen)
    try:
        seller_order = db.query(SellerOrder).filter_by(order_id=order["id"]).first() if "id" in order else db.query(SellerOrder).order_by(SellerOrder.id.desc()).first()
        seller_order.status = "shipped"
        parent = db.query(__import__("app.models", fromlist=["Order"]).Order).filter_by(order_number=order["order_number"]).first()
        parent.status = "shipped"
        parent.payment_status = "paid"
        db.commit()
    finally:
        gen.close()
    return headers, order


def test_buyer_can_open_return_case_after_shipment_and_duplicate_is_blocked(client: TestClient):
    headers, order = _create_order(client, "case-buyer@example.com")
    response = client.post(f"/api/v1/orders/{order['order_number']}/cases", headers=headers,
        json={"case_type": "return", "reason": "Barang yang diterima tidak sesuai deskripsi"})
    assert response.status_code == 201
    assert response.json()["status"] == "open"
    duplicate = client.post(f"/api/v1/orders/{order['order_number']}/cases", headers=headers,
        json={"case_type": "dispute", "reason": "Saya masih memiliki masalah dengan pesanan ini"})
    assert duplicate.status_code == 409
    assert client.get(f"/api/v1/orders/{order['order_number']}/cases", headers=headers).json()["case_type"] == "return"


def test_unshipped_order_cannot_open_case(client: TestClient):
    registered = client.post("/api/v1/auth/register", json={
        "email": "case-pending@example.com", "full_name": "Pending Buyer", "password": "strong-password-123",
    })
    headers = {"Authorization": f"Bearer {registered.json()['access_token']}"}
    gen = app.dependency_overrides[get_db]()
    db = next(gen)
    try:
        store = Store(owner_user_id=registered.json()["user"]["id"], name="Pending Store", slug="pending-case-store")
        db.add(store); db.flush()
        product = Product(store_id=store.id, name="Pending Item", slug="pending-case-item",
                          price_idr=50000, stock_quantity=2, status="active")
        db.add(product); db.commit()
        product_id = product.id
    finally:
        gen.close()
    client.post("/api/v1/cart/items", headers=headers, json={"product_id": product_id, "quantity": 1})
    order = client.post("/api/v1/checkout", headers=headers, json={
        "shipping_address": "Bandung, Jawa Barat", "payment_method": "bank_transfer",
    }).json()
    response = client.post(f"/api/v1/orders/{order['order_number']}/cases", headers=headers,
        json={"case_type": "dispute", "reason": "Saya ingin mengajukan komplain sekarang"})
    assert response.status_code == 409
