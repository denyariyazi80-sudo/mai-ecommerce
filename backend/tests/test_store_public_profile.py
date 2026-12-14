from fastapi.testclient import TestClient
from sqlalchemy import select

from app.db import get_db
from app.models import CartItem, OrderItem, Product, ProductReview, SellerOrder, Store, User


def test_public_store_profile_calculates_only_recorded_store_metrics(client: TestClient):
    db_generator = client.app.dependency_overrides[get_db]()
    db = next(db_generator)
    try:
        seller = User(
            email="profile-seller@example.com",
            username="profile-seller",
            full_name="Profile Seller",
            password_hash="test-hash",
            role="seller",
        )
        buyer = User(
            email="profile-buyer@example.com",
            username="profile-buyer",
            full_name="Profile Buyer",
            password_hash="test-hash",
            role="buyer",
        )
        db.add_all([seller, buyer])
        db.flush()

        store = Store(
            owner_user_id=seller.id,
            name="Toko Profil",
            slug="toko-profil",
            description="Produk lokal",
            status="active",
        )
        db.add(store)
        db.flush()

        product = Product(
            store_id=store.id,
            name="Produk Uji",
            slug="produk-uji-profile",
            description="Produk untuk pengujian profil",
            category_name="Umum",
            price_idr=25000,
            stock_quantity=10,
            status="active",
        )
        db.add(product)
        db.flush()

        completed_order = SellerOrder(
            order_id=9001,
            store_id=store.id,
            status="completed",
            total_amount_idr=50000,
        )
        pending_order = SellerOrder(
            order_id=9002,
            store_id=store.id,
            status="pending",
            total_amount_idr=25000,
        )
        db.add_all([completed_order, pending_order])
        db.flush()

        db.add_all([
            OrderItem(
                order_id=9001,
                seller_order_id=completed_order.id,
                product_id=product.id,
                store_id=store.id,
                product_name=product.name,
                unit_price_idr=25000,
                quantity=2,
            ),
            OrderItem(
                order_id=9002,
                seller_order_id=pending_order.id,
                product_id=product.id,
                store_id=store.id,
                product_name=product.name,
                unit_price_idr=25000,
                quantity=7,
            ),
            CartItem(user_id=buyer.id, product_id=product.id, quantity=1),
            ProductReview(
                product_id=product.id,
                order_id=9001,
                user_id=buyer.id,
                rating=5,
                title="Bagus",
                comment="Sesuai",
            ),
        ])
        db.commit()
        store_id = store.id
    finally:
        db_generator.close()

    by_slug = client.get("/api/v1/stores/toko-profil/profile")
    assert by_slug.status_code == 200
    payload = by_slug.json()
    assert payload["store"]["name"] == "Toko Profil"
    assert payload["metrics"]["sold_quantity_completed"] == 2
    assert payload["metrics"]["current_cart_lines"] == 1
    assert payload["metrics"]["active_product_count"] == 1
    assert payload["metrics"]["rating_average"] == 5.0
    assert payload["metrics"]["rating_count"] == 1
    assert payload["metrics"]["followers"] is None

    by_id = client.get(f"/api/v1/stores/id/{store_id}/profile")
    assert by_id.status_code == 200
    assert by_id.json()["store"]["slug"] == "toko-profil"


def test_public_store_profile_hides_inactive_store(client: TestClient):
    db_generator = client.app.dependency_overrides[get_db]()
    db = next(db_generator)
    try:
        seller = User(
            email="inactive-profile-seller@example.com",
            username="inactive-profile",
            full_name="Inactive Seller",
            password_hash="test-hash",
            role="seller",
        )
        db.add(seller)
        db.flush()
        store = Store(
            owner_user_id=seller.id,
            name="Toko Nonaktif",
            slug="toko-nonaktif",
            description="",
            status="suspended",
        )
        db.add(store)
        db.commit()
    finally:
        db_generator.close()

    response = client.get("/api/v1/stores/toko-nonaktif/profile")
    assert response.status_code == 404
