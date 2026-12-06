from fastapi.testclient import TestClient


def register_user(client: TestClient, email: str) -> str:
    response = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "full_name": "Seller Candidate",
            "password": "strong-password-123",
        },
    )
    assert response.status_code == 201
    return response.json()["access_token"]


def test_seller_can_submit_and_view_nib_profile(client: TestClient):
    token = register_user(client, "nib-seller@example.com")
    headers = {"Authorization": f"Bearer {token}"}
    payload = {
        "nib_number": "1234567890123",
        "business_entity_type": "perorangan",
        "kbli_code": "47711",
        "business_address": "Jl. Contoh No. 10, Bandung",
    }

    submitted = client.put("/api/v1/seller/legal-profile", json=payload, headers=headers)
    assert submitted.status_code == 200
    assert submitted.json()["legal_status"] == "pending_review"
    assert submitted.json()["nib_number"] == payload["nib_number"]

    viewed = client.get("/api/v1/seller/legal-profile", headers=headers)
    assert viewed.status_code == 200
    assert viewed.json()["id"] == submitted.json()["id"]


def test_nib_must_be_13_digits(client: TestClient):
    token = register_user(client, "invalid-nib@example.com")
    response = client.put(
        "/api/v1/seller/legal-profile",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "nib_number": "12345",
            "business_entity_type": "perorangan",
            "kbli_code": "47711",
            "business_address": "Jl. Contoh No. 10, Bandung",
        },
    )
    assert response.status_code == 422


def test_duplicate_nib_is_rejected(client: TestClient):
    first = register_user(client, "nib-first@example.com")
    second = register_user(client, "nib-second@example.com")
    payload = {
        "nib_number": "1234567890123",
        "business_entity_type": "perorangan",
        "kbli_code": "47711",
        "business_address": "Jl. Contoh No. 10, Bandung",
    }
    assert client.put(
        "/api/v1/seller/legal-profile",
        headers={"Authorization": f"Bearer {first}"},
        json=payload,
    ).status_code == 200
    duplicate = client.put(
        "/api/v1/seller/legal-profile",
        headers={"Authorization": f"Bearer {second}"},
        json=payload,
    )
    assert duplicate.status_code == 409


def test_buyer_cannot_verify_nib(client: TestClient):
    token = register_user(client, "nib-not-admin@example.com")
    response = client.get(
        "/api/v1/admin/seller-legal-profiles",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 403
