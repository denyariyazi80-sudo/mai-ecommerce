from fastapi.testclient import TestClient


def _token(client: TestClient, email: str) -> str:
    response = client.post("/api/v1/auth/register", json={
        "email": email, "full_name": "Address Buyer", "password": "strong-password-123"
    })
    assert response.status_code == 201
    return response.json()["access_token"]


def _payload(**overrides):
    data = {
        "recipient_name": "Dewi Pembeli",
        "phone": "081234567890",
        "label": "Rumah",
        "province": "Jawa Barat",
        "city": "Bandung",
        "district": "Coblong",
        "postal_code": "40132",
        "address_line": "Jl. Dago No. 10, dekat taman",
        "notes": "Pagar hitam",
        "is_default": False,
    }
    data.update(overrides)
    return data


def test_buyer_can_create_list_update_and_delete_addresses(client: TestClient):
    token = _token(client, "address-flow@example.com")
    headers = {"Authorization": f"Bearer {token}"}
    created = client.post("/api/v1/addresses", headers=headers, json=_payload())
    assert created.status_code == 201
    first = created.json()
    assert first["is_default"] is True

    second = client.post("/api/v1/addresses", headers=headers, json=_payload(label="Kantor"))
    assert second.status_code == 201
    assert second.json()["is_default"] is False

    listed = client.get("/api/v1/addresses", headers=headers)
    assert listed.status_code == 200
    assert len(listed.json()) == 2

    changed = client.put(f"/api/v1/addresses/{first['id']}", headers=headers, json=_payload(recipient_name="Dewi A."))
    assert changed.status_code == 200
    assert changed.json()["is_default"] is True

    selected = client.post(f"/api/v1/addresses/{second.json()['id']}/default", headers=headers)
    assert selected.status_code == 200
    assert selected.json()["is_default"] is True
    refreshed = client.get("/api/v1/addresses", headers=headers).json()
    assert sum(item["is_default"] for item in refreshed) == 1

    deleted = client.delete(f"/api/v1/addresses/{second.json()['id']}", headers=headers)
    assert deleted.status_code == 204
    remaining = client.get("/api/v1/addresses", headers=headers).json()
    assert len(remaining) == 1
    assert remaining[0]["is_default"] is True


def test_buyer_cannot_read_or_modify_another_users_address(client: TestClient):
    owner = {"Authorization": f"Bearer {_token(client, 'address-owner@example.com')}"}
    other = {"Authorization": f"Bearer {_token(client, 'address-other@example.com')}"}
    created = client.post("/api/v1/addresses", headers=owner, json=_payload())
    address_id = created.json()["id"]

    assert client.get("/api/v1/addresses", headers=other).json() == []
    assert client.put(f"/api/v1/addresses/{address_id}", headers=other, json=_payload()).status_code == 404
    assert client.delete(f"/api/v1/addresses/{address_id}", headers=other).status_code == 404
