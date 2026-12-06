from fastapi.testclient import TestClient


def test_review_list_rejects_unknown_product(client: TestClient):
    response = client.get("/api/v1/products/999/reviews")
    assert response.status_code == 404


def test_review_creation_requires_authentication(client: TestClient):
    response = client.post(
        "/api/v1/products/1/reviews",
        json={"order_number": "MAI-12345678", "rating": 5, "title": "Bagus", "comment": "Produk sesuai."},
    )
    assert response.status_code == 401


def test_review_rating_must_be_between_one_and_five(client: TestClient):
    registered = client.post(
        "/api/v1/auth/register",
        json={
            "email": "review-validation@example.com",
            "full_name": "Review Buyer",
            "password": "strong-password-123",
        },
    )
    token = registered.json()["access_token"]
    response = client.post(
        "/api/v1/products/1/reviews",
        headers={"Authorization": f"Bearer {token}"},
        json={"order_number": "MAI-12345678", "rating": 6},
    )
    assert response.status_code == 422
