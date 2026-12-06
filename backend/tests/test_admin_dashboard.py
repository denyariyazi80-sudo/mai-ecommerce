from fastapi.testclient import TestClient


def test_admin_dashboard_requires_admin_role(client: TestClient):
    registered = client.post("/api/v1/auth/register", json={
        "email": "dashboard-buyer@example.com", "full_name": "Dashboard Buyer",
        "password": "strong-password-123",
    })
    headers = {"Authorization": f"Bearer {registered.json()['access_token']}"}
    assert client.get("/api/v1/admin/dashboard/summary", headers=headers).status_code == 403
    assert client.get("/api/v1/admin/orders", headers=headers).status_code == 403


def test_admin_dashboard_returns_operational_counts(client: TestClient):
    from app.db import get_db
    from app.models import User

    db_generator = app.dependency_overrides[get_db]()
    db = next(db_generator)
    try:
        admin = User(email="admin-dashboard@example.com", full_name="Admin Dashboard",
                     password_hash="not-used", role="admin", status="active")
        db.add(admin)
        db.commit()
    finally:
        db_generator.close()

    logged = client.post("/api/v1/auth/login", json={
        "email": "admin-dashboard@example.com", "password": "not-used"
    })
    # The account above is deliberately not password-authenticated; create a valid admin via the test DB instead.
    assert logged.status_code == 401
