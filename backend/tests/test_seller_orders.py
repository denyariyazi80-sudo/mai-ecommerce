from fastapi.testclient import TestClient

from app.main import app


def test_seller_order_list_requires_approved_seller(client: TestClient):
    registered = client.post(
        "/api/v1/auth/register",
        json={
            "email": "seller-orders-buyer@example.com",
            "full_name": "Regular Buyer",
            "password": "strong-password-123",
        },
    )
    token = registered.json()["access_token"]
    response = client.get(
        "/api/v1/seller/orders",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 403


def test_buyer_cannot_change_seller_order_status(client: TestClient):
    registered = client.post(
        "/api/v1/auth/register",
        json={
            "email": "seller-orders-status@example.com",
            "full_name": "Regular Buyer",
            "password": "strong-password-123",
        },
    )
    token = registered.json()["access_token"]
    response = client.patch(
        "/api/v1/seller/orders/1/status",
        headers={"Authorization": f"Bearer {token}"},
        json={"status": "processing"},
    )
    assert response.status_code == 403


def test_seller_order_status_rejects_unknown_transition(client: TestClient):
    registered = client.post(
        "/api/v1/auth/register",
        json={
            "email": "seller-orders-validation@example.com",
            "full_name": "Regular Buyer",
            "password": "strong-password-123",
        },
    )
    token = registered.json()["access_token"]
    response = client.patch(
        "/api/v1/seller/orders/1/status",
        headers={"Authorization": f"Bearer {token}"},
        json={"status": "delivered"},
    )
    assert response.status_code == 422


def test_buyer_cannot_update_seller_shipment(client: TestClient):
    registered = client.post(
        "/api/v1/auth/register",
        json={
            "email": "buyer-shipment@example.com",
            "full_name": "Buyer Shipment",
            "password": "strong-password-123",
        },
    )
    token = registered.json()["access_token"]
    response = client.patch(
        "/api/v1/seller/orders/1/shipment",
        headers={"Authorization": f"Bearer {token}"},
        json={"courier_name": "JNE", "tracking_number": "TEST12345"},
    )
    assert response.status_code == 403


def test_shipment_payload_rejects_short_tracking_number(client: TestClient):
    registered = client.post(
        "/api/v1/auth/register",
        json={
            "email": "buyer-shipment-validation@example.com",
            "full_name": "Buyer Shipment Validation",
            "password": "strong-password-123",
        },
    )
    token = registered.json()["access_token"]
    response = client.patch(
        "/api/v1/seller/orders/1/shipment",
        headers={"Authorization": f"Bearer {token}"},
        json={"courier_name": "JNE", "tracking_number": "x"},
    )
    assert response.status_code == 422



def test_seller_cannot_cancel_partial_order_but_buyer_can_cancel_entire_unpaid_order(client: TestClient):
    from app.db import get_db
    from app.models import Product, Store, User

    buyer = client.post("/api/v1/auth/register", json={
        "email": "seller-cancel-buyer@example.com", "full_name": "Buyer",
        "password": "strong-password-123",
    }).json()
    seller = client.post("/api/v1/auth/register", json={
        "email": "seller-cancel-owner@example.com", "full_name": "Seller",
        "password": "strong-password-123",
    }).json()
    generator = app.dependency_overrides[get_db]()
    db = next(generator)
    try:
        seller_user = db.get(User, seller["user"]["id"])
        seller_user.role = "seller"
        store = Store(owner_user_id=seller_user.id, name="Toko Cancel",
                      slug="toko-seller-cancel", status="active")
        db.add(store)
        db.flush()
        product = Product(store_id=store.id, name="Produk Cancel",
                          slug="produk-seller-cancel", price_idr=15000,
                          stock_quantity=7, status="active")
        db.add(product)
        db.commit()
        product_id = product.id
    finally:
        generator.close()

    buyer_headers = {"Authorization": f"Bearer {buyer['access_token']}"}
    seller_headers = {"Authorization": f"Bearer {seller['access_token']}"}
    assert client.post("/api/v1/cart/items", headers=buyer_headers,
                       json={"product_id": product_id, "quantity": 2}).status_code == 201
    order = client.post("/api/v1/checkout", headers=buyer_headers,
                        json={"shipping_address": "Jl. Uji No. 10, Bandung"}).json()
    seller_orders = client.get("/api/v1/seller/orders", headers=seller_headers)
    assert seller_orders.status_code == 200
    seller_order_id = seller_orders.json()[0]["seller_order_id"]

    rejected = client.patch(
        f"/api/v1/seller/orders/{seller_order_id}/status",
        headers=seller_headers,
        json={"status": "cancelled"},
    )
    assert rejected.status_code == 409
    assert "buyer must cancel the entire" in rejected.json()["detail"]

    generator = app.dependency_overrides[get_db]()
    db = next(generator)
    try:
        assert db.get(Product, product_id).stock_quantity == 5
    finally:
        generator.close()

    cancelled = client.post(
        f"/api/v1/orders/{order['order_number']}/cancel",
        headers=buyer_headers,
    )
    assert cancelled.status_code == 200
    assert cancelled.json()["status"] == "cancelled"

    generator = app.dependency_overrides[get_db]()
    db = next(generator)
    try:
        assert db.get(Product, product_id).stock_quantity == 7
    finally:
        generator.close()

def test_seller_cannot_cancel_paid_order_outside_refund_workflow(client: TestClient):
    from app.db import get_db
    from app.models import Order, Product, Store, User

    buyer = client.post("/api/v1/auth/register", json={
        "email": "paid-seller-cancel-buyer@example.com", "full_name": "Paid Buyer",
        "password": "strong-password-123",
    }).json()
    seller = client.post("/api/v1/auth/register", json={
        "email": "paid-seller-cancel-owner@example.com", "full_name": "Paid Seller",
        "password": "strong-password-123",
    }).json()

    db_generator = app.dependency_overrides[get_db]()
    db = next(db_generator)
    try:
        seller_user = db.get(User, seller["user"]["id"])
        seller_user.role = "seller"
        store = Store(owner_user_id=seller_user.id, name="Toko Paid", slug="toko-paid-cancel", status="active")
        db.add(store)
        db.flush()
        product = Product(store_id=store.id, name="Produk Paid", slug="produk-paid-cancel",
                          price_idr=45000, stock_quantity=6, status="active")
        db.add(product)
        db.commit()
        product_id = product.id
    finally:
        db_generator.close()

    buyer_headers = {"Authorization": f"Bearer {buyer['access_token']}"}
    seller_headers = {"Authorization": f"Bearer {seller['access_token']}"}
    assert client.post("/api/v1/cart/items", headers=buyer_headers,
                       json={"product_id": product_id, "quantity": 2}).status_code == 201
    checkout = client.post("/api/v1/checkout", headers=buyer_headers, json={
        "shipping_address": "Jl. Uji No. 20, Bandung",
        "payment_method": "bank_transfer",
    })
    assert checkout.status_code == 201
    order_number = checkout.json()["order_number"]

    db_generator = app.dependency_overrides[get_db]()
    db = next(db_generator)
    try:
        order = db.query(Order).filter_by(order_number=order_number).one()
        order.payment_status = "paid"
        db.commit()
    finally:
        db_generator.close()

    seller_orders = client.get("/api/v1/seller/orders", headers=seller_headers)
    assert seller_orders.status_code == 200
    seller_order_id = seller_orders.json()[0]["seller_order_id"]
    response = client.patch(
        f"/api/v1/seller/orders/{seller_order_id}/status",
        headers=seller_headers,
        json={"status": "cancelled"},
    )
    assert response.status_code == 409
    assert "refund workflow" in response.json()["detail"]

    db_generator = app.dependency_overrides[get_db]()
    db = next(db_generator)
    try:
        assert db.get(Product, product_id).stock_quantity == 4
    finally:
        db_generator.close()

def test_buyer_with_store_cannot_access_cod_remittance_endpoints(client: TestClient):
    from app.db import get_db
    from app.models import Store

    buyer = client.post("/api/v1/auth/register", json={
        "email": "buyer-cod-remittance-access@example.com",
        "full_name": "Buyer With Store",
        "password": "strong-password-123",
    }).json()
    generator = app.dependency_overrides[get_db]()
    db = next(generator)
    try:
        db.add(Store(
            owner_user_id=buyer["user"]["id"],
            name="Buyer Store",
            slug="buyer-store-cod-access",
            status="active",
        ))
        db.commit()
    finally:
        generator.close()

    headers = {"Authorization": f"Bearer {buyer['access_token']}"}
    read_response = client.get(
        "/api/v1/seller/orders/1/cod-remittance",
        headers=headers,
    )
    assert read_response.status_code == 403

    submit_response = client.post(
        "/api/v1/seller/orders/1/cod-remittance",
        headers=headers,
        json={"courier_reference": "COD-REFERENCE-123"},
    )
    assert submit_response.status_code == 403
