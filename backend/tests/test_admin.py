from fastapi.testclient import TestClient


def test_buyer_cannot_access_admin_seller_queue(client: TestClient):
    registered = client.post(
        "/api/v1/auth/register",
        json={
            "email": "not-admin@example.com",
            "full_name": "Regular Buyer",
            "password": "strong-password-123",
        },
    )
    token = registered.json()["access_token"]
    response = client.get(
        "/api/v1/admin/seller-applications",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 403


def test_buyer_cannot_approve_seller_application(client: TestClient):
    registered = client.post(
        "/api/v1/auth/register",
        json={
            "email": "buyer-approval@example.com",
            "full_name": "Regular Buyer",
            "password": "strong-password-123",
        },
    )
    token = registered.json()["access_token"]
    response = client.post(
        "/api/v1/admin/seller-applications/1/approve",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 403
