def _register(client, email):
    response = client.post("/api/v1/auth/register", json={
        "email": email, "full_name": "Support User", "password": "strong-password-123"
    })
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def test_user_can_create_and_reply_to_support_ticket(client):
    headers = _register(client, "support-buyer@example.com")
    created = client.post("/api/v1/support/tickets", headers=headers, json={
        "category": "order", "subject": "Pesanan belum diterima",
        "message": "Saya ingin menanyakan status pesanan saya yang belum diterima."
    })
    assert created.status_code == 201
    ticket_number = created.json()["ticket_number"]
    assert client.get("/api/v1/support/tickets", headers=headers).status_code == 200
    reply = client.post(f"/api/v1/support/tickets/{ticket_number}/messages", headers=headers,
        json={"message": "Mohon dibantu tindak lanjutnya."})
    assert reply.status_code == 201


def test_user_cannot_read_another_users_ticket(client):
    owner = _register(client, "support-owner@example.com")
    stranger = _register(client, "support-stranger@example.com")
    created = client.post("/api/v1/support/tickets", headers=owner, json={
        "category": "other", "subject": "Pertanyaan bantuan",
        "message": "Saya memerlukan bantuan untuk akun saya."
    }).json()
    response = client.get(f"/api/v1/support/tickets/{created['ticket_number']}", headers=stranger)
    assert response.status_code == 404
