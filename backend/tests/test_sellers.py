from fastapi.testclient import TestClient


def register_buyer(client: TestClient) -> str:
    response = client.post(
        "/api/v1/auth/register",
        json={
            "email": "seller-candidate@example.com",
            "full_name": "Seller Candidate",
            "password": "strong-password-123",
        },
    )
    assert response.status_code == 201
    return response.json()["access_token"]


def test_seller_application_requires_authentication(client: TestClient):
    response = client.post(
        "/api/v1/seller/applications",
        json={
            "business_name": "Toko Contoh",
            "contact_phone": "+628123456789",
            "description": "Produk lokal",
        },
    )
    assert response.status_code == 401


def test_buyer_can_submit_and_view_seller_application(client: TestClient):
    token = register_buyer(client)
    headers = {"Authorization": f"Bearer {token}"}
    payload = {
        "business_name": "Toko Contoh",
        "contact_phone": "+628123456789",
        "description": "Produk lokal berkualitas",
    }

    created = client.post("/api/v1/seller/applications", json=payload, headers=headers)
    assert created.status_code == 201
    assert created.json()["status"] == "pending"
    assert created.json()["business_name"] == "Toko Contoh"

    viewed = client.get("/api/v1/seller/applications/me", headers=headers)
    assert viewed.status_code == 200
    assert viewed.json()["id"] == created.json()["id"]


def test_buyer_cannot_create_store_without_approval(client: TestClient):
    token = register_buyer(client)
    response = client.post(
        "/api/v1/seller/stores",
        headers={"Authorization": f"Bearer {token}"},
        json={"name": "Toko Contoh", "slug": "toko-contoh"},
    )
    assert response.status_code == 403



def test_buyer_cannot_read_seller_store_profile(client: TestClient):
    registered = client.post(
        "/api/v1/auth/register",
        json={
            "email": "seller-store-profile@example.com",
            "full_name": "Regular Buyer",
            "password": "strong-password-123",
        },
    )
    token = registered.json()["access_token"]
    response = client.get(
        "/api/v1/seller/stores/me",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 403
