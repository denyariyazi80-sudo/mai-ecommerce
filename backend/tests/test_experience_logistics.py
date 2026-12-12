from fastapi.testclient import TestClient


def register_buyer(client: TestClient, username: str, email: str) -> str:
    response = client.post("/api/v1/auth/register", json={
        "username": username,
        "email": email,
        "full_name": "Experience Buyer",
        "password": "strong-password-123",
    })
    assert response.status_code == 201, response.text
    return response.json()["access_token"]


def test_experience_review_eligibility_requires_authentication(client: TestClient):
    response = client.get("/api/v1/reviews/eligible")
    assert response.status_code == 401


def test_buyer_can_load_empty_experience_review_queue(client: TestClient):
    token = register_buyer(client, "experience_queue", "experience-queue@example.com")
    response = client.get(
        "/api/v1/reviews/eligible",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 200
    assert response.json() == []


def test_buyer_tracking_requires_authentication(client: TestClient):
    response = client.get("/api/v1/logistics/orders/MAI-UNKNOWN/tracking")
    assert response.status_code == 401


def test_courier_provider_catalog_is_public_and_does_not_expose_credentials(client: TestClient):
    response = client.get("/api/v1/logistics/providers")
    assert response.status_code == 200
    assert isinstance(response.json(), list)
    assert all("api_key" not in item and "secret" not in item for item in response.json())


def test_buyer_cannot_bootstrap_courier_providers(client: TestClient):
    token = register_buyer(client, "provider_buyer", "provider-buyer@example.com")
    response = client.post(
        "/api/v1/logistics/providers/bootstrap-manual",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 403


def test_public_courier_review_summary_is_aggregate_only(client: TestClient):
    response = client.get("/api/v1/logistics/reviews/summary")
    assert response.status_code == 200
    assert response.json() == {"couriers": []}
