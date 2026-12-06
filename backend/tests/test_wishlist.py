from fastapi.testclient import TestClient


def test_wishlist_requires_authentication(client: TestClient):
    response = client.get("/api/v1/wishlist")
    assert response.status_code == 401


def test_wishlist_add_requires_authentication(client: TestClient):
    response = client.post("/api/v1/wishlist/1")
    assert response.status_code == 401


def test_wishlist_rejects_unknown_product(client: TestClient):
    registered = client.post(
        "/api/v1/auth/register",
        json={
            "email": "wishlist-buyer@example.com",
            "full_name": "Wishlist Buyer",
            "password": "strong-password-123",
        },
    )
    token = registered.json()["access_token"]
    response = client.post(
        "/api/v1/wishlist/999",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 404


def test_wishlist_delete_unknown_item_returns_not_found(client: TestClient):
    registered = client.post(
        "/api/v1/auth/register",
        json={
            "email": "wishlist-delete@example.com",
            "full_name": "Wishlist Delete",
            "password": "strong-password-123",
        },
    )
    token = registered.json()["access_token"]
    response = client.delete(
        "/api/v1/wishlist/999",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 404
