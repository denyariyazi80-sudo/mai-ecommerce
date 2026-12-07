from fastapi.testclient import TestClient

from app.main import app


def test_admin_dashboard_requires_admin_role(client: TestClient):
    registered = client.post("/api/v1/auth/register", json={
        "email": "dashboard-buyer@example.com", "full_name": "Dashboard Buyer",
        "password": "strong-password-123",
    })
    headers = {"Authorization": f"Bearer {registered.json()['access_token']}"}
    assert client.get("/api/v1/admin/dashboard/summary", headers=headers).status_code == 403
    assert client.get("/api/v1/admin/orders", headers=headers).status_code == 403


def test_admin_dashboard_requires_authentication(client: TestClient):
    assert client.get("/api/v1/admin/dashboard/summary").status_code == 401
    assert client.get("/api/v1/admin/orders").status_code == 401


def test_admin_can_read_dashboard_summary_and_order_monitor(client: TestClient):
    from app.db import get_db
    from app.models import Order, SellerOrder, User

    admin = client.post("/api/v1/auth/register", json={
        "email": "real-admin-dashboard@example.com", "full_name": "Admin Dashboard",
        "password": "strong-password-123",
    }).json()
    db_generator = app.dependency_overrides[get_db]()
    db = next(db_generator)
    try:
        admin_user = db.get(User, admin["user"]["id"])
        admin_user.role = "admin"
        buyer = User(email="dashboard-order-buyer@example.com", username="dashboard_order_buyer",
                     full_name="Order Buyer", password_hash="not-used", role="buyer", status="active")
        db.add(buyer)
        db.flush()
        order = Order(user_id=buyer.id, order_number="MAI-ADMIN-TEST01", status="pending",
                      payment_status="unpaid", payment_method="bank_transfer",
                      total_amount_idr=125000, shipping_address="Jl. Uji No. 1, Bandung")
        db.add(order)
        db.flush()
        db.add(SellerOrder(order_id=order.id, store_id=999, status="pending", total_amount_idr=125000))
        db.commit()
    finally:
        db_generator.close()

    headers = {"Authorization": f"Bearer {admin['access_token']}"}
    summary = client.get("/api/v1/admin/dashboard/summary", headers=headers)
    assert summary.status_code == 200
    assert summary.json()["orders_total"] == 1
    assert summary.json()["orders_pending"] == 1
    assert summary.json()["gross_order_value_idr"] == 125000

    all_orders = client.get("/api/v1/admin/orders?limit=100", headers=headers)
    assert all_orders.status_code == 200
    assert len(all_orders.json()) == 1
    assert all_orders.json()[0]["order_number"] == "MAI-ADMIN-TEST01"
    assert all_orders.json()[0]["seller_orders"][0]["status"] == "pending"

    filtered = client.get("/api/v1/admin/orders?order_status=cancelled", headers=headers)
    assert filtered.status_code == 200
    assert filtered.json() == []


def test_admin_order_monitor_validates_filters_and_limits(client: TestClient):
    from app.db import get_db
    from app.models import User

    admin = client.post("/api/v1/auth/register", json={
        "email": "admin-filter-dashboard@example.com", "full_name": "Admin Filter",
        "password": "strong-password-123",
    }).json()
    db_generator = app.dependency_overrides[get_db]()
    db = next(db_generator)
    try:
        db.get(User, admin["user"]["id"]).role = "admin"
        db.commit()
    finally:
        db_generator.close()
    headers = {"Authorization": f"Bearer {admin['access_token']}"}
    assert client.get("/api/v1/admin/orders?order_status=unknown", headers=headers).status_code == 422
    assert client.get("/api/v1/admin/orders?limit=101", headers=headers).status_code == 422
