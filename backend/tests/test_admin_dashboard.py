from fastapi.testclient import TestClient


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
