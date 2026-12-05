from fastapi.testclient import TestClient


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
