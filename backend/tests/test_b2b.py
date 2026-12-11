from fastapi.testclient import TestClient

from app.db import get_db
from app.models import Store, User


def _register(client: TestClient, email: str, name: str):
    response = client.post("/api/v1/auth/register", json={
        "email": email, "full_name": name, "password": "strong-password-123",
    })
    assert response.status_code == 201
    return response.json()


def test_b2b_rfq_quotation_and_acceptance_flow(client: TestClient):
    from app.db import get_db
    from app.models import Store, User

    buyer = _register(client, "b2b-buyer@example.com", "B2B Buyer")
    seller = _register(client, "b2b-seller@example.com", "B2B Seller")
    generator = app.dependency_overrides[get_db]()
    db = next(generator)
    try:
        seller_user = db.get(User, seller["user"]["id"])
        seller_user.role = "seller"
        store = Store(
            owner_user_id=seller_user.id,
            name="Supplier Bandung",
            slug="supplier-bandung-b2b",
            status="active",
        )
        db.add(store)
        db.commit()
    finally:
        generator.close()

    buyer_headers = {"Authorization": f"Bearer {buyer['access_token']}"}
    seller_headers = {"Authorization": f"Bearer {seller['access_token']}"}

    created = client.post("/api/v1/b2b/rfqs", headers=buyer_headers, json={
        "title": "Pengadaan 500 kemasan kopi",
        "description": "Kemasan standing pouch custom logo",
        "quantity": 500,
        "unit": "pcs",
        "target_price_idr": 2500,
        "delivery_city": "Bandung",
    })
    assert created.status_code == 201
    rfq_id = created.json()["id"]
    assert created.json()["status"] == "open"

    visible = client.get("/api/v1/b2b/rfqs/open", headers=seller_headers)
    assert visible.status_code == 200
    assert any(item["id"] == rfq_id for item in visible.json())

    quote = client.post(f"/api/v1/b2b/rfqs/{rfq_id}/quotations", headers=seller_headers, json={
        "unit_price_idr": 2200,
        "minimum_order_quantity": 300,
        "lead_time_days": 10,
        "notes": "Harga termasuk cetak satu warna",
        "validity_days": 7,
    })
    assert quote.status_code == 201
    quote_id = quote.json()["id"]

    received = client.get(f"/api/v1/b2b/rfqs/{rfq_id}/quotations", headers=buyer_headers)
    assert received.status_code == 200
    assert received.json()[0]["unit_price_idr"] == 2200

    accepted = client.post(
        f"/api/v1/b2b/rfqs/{rfq_id}/quotations/{quote_id}/accept",
        headers=buyer_headers,
    )
    assert accepted.status_code == 200
    assert accepted.json()["status"] == "accepted"

    closed = client.get("/api/v1/b2b/rfqs/open", headers=seller_headers)
    assert all(item["id"] != rfq_id for item in closed.json())


def test_b2b_rfq_requires_authentication_and_seller_cannot_create(client: TestClient):
    assert client.post("/api/v1/b2b/rfqs", json={
        "title": "Pengadaan bahan baku", "quantity": 20, "delivery_city": "Bandung",
    }).status_code == 401

    seller = _register(client, "b2b-only-seller@example.com", "Seller Only")
    generator = app.dependency_overrides[get_db]()
    db = next(generator)
    try:
        user = db.get(User, seller["user"]["id"])
        user.role = "seller"
        db.commit()
    finally:
        generator.close()
    response = client.post("/api/v1/b2b/rfqs", headers={
        "Authorization": f"Bearer {seller['access_token']}",
    }, json={"title": "Pengadaan bahan baku", "quantity": 20, "delivery_city": "Bandung"})
    assert response.status_code == 403


from app.main import app
