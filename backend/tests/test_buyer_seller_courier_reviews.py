from fastapi.testclient import TestClient

from app.db import get_db
from app.main import app
from app.models import Product, SellerOrder, Store, User


def _register(client: TestClient, email: str) -> dict:
    response = client.post("/api/v1/auth/register", json={
        "email": email,
        "full_name": "Review Flow Test",
        "password": "strong-password-123",
    })
    assert response.status_code == 201, response.text
    return response.json()


def _db_session():
    generator = app.dependency_overrides[get_db]()
    return generator, next(generator)


def _completed_order(client: TestClient, email: str):
    buyer = _register(client, email)
    headers = {"Authorization": f"Bearer {buyer['access_token']}"}
    generator, db = _db_session()
    try:
        store = Store(
            owner_user_id=buyer["user"]["id"],
            name="Toko Ulasan",
            slug=f"toko-ulasan-{buyer['user']['id']}",
            status="active",
        )
        db.add(store)
        db.flush()
        product = Product(
            store_id=store.id,
            name="Produk Ulasan",
            slug=f"produk-ulasan-{buyer['user']['id']}",
            price_idr=25000,
            stock_quantity=5,
            status="active",
        )
        db.add(product)
        db.commit()
        product_id = product.id
    finally:
        generator.close()

    added = client.post("/api/v1/cart/items", headers=headers, json={
        "product_id": product_id,
        "quantity": 1,
    })
    assert added.status_code == 201, added.text
    checkout = client.post("/api/v1/checkout", headers=headers, json={
        "shipping_address": "Jl. Ulasan No. 1, Bandung",
        "payment_method": "cod",
    })
    assert checkout.status_code == 201, checkout.text

    generator, db = _db_session()
    try:
        seller_order = db.query(SellerOrder).one()
        seller_order.status = "delivered"
        seller_order.courier_name = "JNE"
        seller_order.tracking_number = "JNE-TEST-12345"
        seller_order_id = seller_order.id
        db.commit()
    finally:
        generator.close()
    return buyer, headers, seller_order_id, product_id


def _review_payload(seller_order_id: int, product_id: int):
    return {
        "seller_order_id": seller_order_id,
        "product_ratings": {str(product_id): 5},
        "seller_rating": 5,
        "seller_communication_rating": 4,
        "seller_fulfillment_rating": 5,
        "seller_comment": "Seller responsif dan pesanan sesuai.",
        "delivery_rating": 4,
        "delivery_punctuality_rating": 4,
        "delivery_handling_rating": 5,
        "courier_attitude_rating": 4,
        "delivery_comment": "Paket diterima dengan baik.",
    }


def test_buyer_can_review_seller_and_courier_after_delivery(client: TestClient):
    _, headers, seller_order_id, product_id = _completed_order(
        client, "buyer-review-flow@example.com"
    )
    eligible = client.get("/api/v1/reviews/eligible", headers=headers)
    assert eligible.status_code == 200
    assert len(eligible.json()) == 1
    assert eligible.json()[0]["courier_name"] == "JNE"

    submitted = client.post(
        f"/api/v1/seller-orders/{seller_order_id}/experience-review",
        headers=headers,
        json=_review_payload(seller_order_id, product_id),
    )
    assert submitted.status_code == 201, submitted.text

    eligible_after = client.get("/api/v1/reviews/eligible", headers=headers)
    assert eligible_after.status_code == 200
    assert eligible_after.json() == []


def test_buyer_cannot_submit_duplicate_seller_or_courier_review(client: TestClient):
    _, headers, seller_order_id, product_id = _completed_order(
        client, "buyer-review-duplicate@example.com"
    )
    payload = _review_payload(seller_order_id, product_id)
    first = client.post(
        f"/api/v1/seller-orders/{seller_order_id}/experience-review",
        headers=headers,
        json=payload,
    )
    assert first.status_code == 201, first.text

    duplicate = client.post(
        f"/api/v1/seller-orders/{seller_order_id}/experience-review",
        headers=headers,
        json=payload,
    )
    assert duplicate.status_code == 409


def test_public_seller_and_courier_reputation_uses_published_reviews(client: TestClient):
    buyer, headers, seller_order_id, product_id = _completed_order(
        client, "buyer-review-public@example.com"
    )
    submitted = client.post(
        f"/api/v1/seller-orders/{seller_order_id}/experience-review",
        headers=headers,
        json=_review_payload(seller_order_id, product_id),
    )
    assert submitted.status_code == 201, submitted.text

    generator, db = _db_session()
    try:
        seller_order = db.get(SellerOrder, seller_order_id)
        store_id = seller_order.store_id
    finally:
        generator.close()

    store_reviews = client.get(f"/api/v1/stores/{store_id}/reviews")
    assert store_reviews.status_code == 200
    assert store_reviews.json()["review_count"] == 1
    assert store_reviews.json()["average_rating"] == 5.0

    courier_reviews = client.get("/api/v1/logistics/reviews/summary")
    assert courier_reviews.status_code == 200
    jne = next(row for row in courier_reviews.json()["couriers"] if row["courier_name"] == "JNE")
    assert jne["review_count"] == 1
    assert jne["average_rating"] == 4.0


def test_non_admin_cannot_read_or_moderate_experience_reviews(client: TestClient):
    buyer, headers, seller_order_id, product_id = _completed_order(
        client, "buyer-review-permission@example.com"
    )
    submitted = client.post(
        f"/api/v1/seller-orders/{seller_order_id}/experience-review",
        headers=headers,
        json=_review_payload(seller_order_id, product_id),
    )
    assert submitted.status_code == 201, submitted.text

    queue = client.get("/api/v1/admin/reviews", headers=headers)
    assert queue.status_code == 403
    moderation = client.patch(
        "/api/v1/admin/reviews/seller/1",
        headers=headers,
        json={"moderation_status": "hidden"},
    )
    assert moderation.status_code == 403


def test_admin_can_hide_experience_reviews_from_public_reputation(client: TestClient):
    _, buyer_headers, seller_order_id, product_id = _completed_order(
        client, "buyer-review-admin@example.com"
    )
    submitted = client.post(
        f"/api/v1/seller-orders/{seller_order_id}/experience-review",
        headers=buyer_headers,
        json=_review_payload(seller_order_id, product_id),
    )
    assert submitted.status_code == 201, submitted.text

    admin = _register(client, "admin-review-flow@example.com")
    generator, db = _db_session()
    try:
        admin_user = db.get(User, admin["user"]["id"])
        admin_user.role = "admin"
        db.commit()
    finally:
        generator.close()

    admin_headers = {"Authorization": f"Bearer {admin['access_token']}"}
    queue = client.get("/api/v1/admin/reviews", headers=admin_headers)
    assert queue.status_code == 200
    seller_review = queue.json()["seller_reviews"][0]
    delivery_review = queue.json()["delivery_reviews"][0]

    hidden_seller = client.patch(
        f"/api/v1/admin/reviews/seller/{seller_review['id']}",
        headers=admin_headers,
        json={"moderation_status": "hidden"},
    )
    assert hidden_seller.status_code == 200
    hidden_delivery = client.patch(
        f"/api/v1/admin/reviews/delivery/{delivery_review['id']}",
        headers=admin_headers,
        json={"moderation_status": "hidden"},
    )
    assert hidden_delivery.status_code == 200

    public_couriers = client.get("/api/v1/logistics/reviews/summary")
    assert public_couriers.status_code == 200
    assert public_couriers.json() == {"couriers": []}
