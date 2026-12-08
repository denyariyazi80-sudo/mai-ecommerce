from fastapi.testclient import TestClient


def register(client: TestClient, email: str) -> str:
    response = client.post(
        "/api/v1/auth/register",
        json={"email": email, "full_name": "UMKM Test", "password": "strong-password-123"},
    )
    assert response.status_code == 201
    return response.json()["access_token"]


def test_academy_course_catalog_is_public(client: TestClient):
    response = client.get("/api/v1/academy/courses")
    assert response.status_code == 200
    assert isinstance(response.json(), list)


def test_academy_enrollment_requires_authentication(client: TestClient):
    response = client.post("/api/v1/academy/courses/1/enroll")
    assert response.status_code == 401


def test_academy_enrollment_rejects_unknown_course(client: TestClient):
    token = register(client, "academy-student@example.com")
    response = client.post(
        "/api/v1/academy/courses/999/enroll",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 404


def test_b2b_partner_requires_seller_role_and_verified_nib(client: TestClient):
    token = register(client, "b2b-buyer@example.com")
    response = client.post(
        "/api/v1/b2b/partner-applications",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "business_name": "UMKM Contoh",
            "partner_type": "supplier",
            "product_categories": "Makanan ringan",
            "monthly_capacity_units": 500,
            "minimum_order_quantity": 20,
            "service_area": "Bandung Raya",
            "business_description": "Produsen makanan ringan lokal",
        },
    )
    assert response.status_code == 403


def test_public_b2b_directory_only_returns_approved_partners(client: TestClient):
    response = client.get("/api/v1/b2b/partners")
    assert response.status_code == 200
    assert response.json() == []
