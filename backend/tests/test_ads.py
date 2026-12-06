def test_ad_slots_are_seeded_by_migration_or_empty_before_migration(client):
    response = client.get("/api/v1/ad-slots")
    assert response.status_code == 200
    assert isinstance(response.json(), list)


def test_buyer_cannot_create_ad_campaign(client):
    registered = client.post("/api/v1/auth/register", json={
        "email": "ads-buyer@example.com", "full_name": "Ads Buyer",
        "password": "strong-password-123"
    })
    headers = {"Authorization": f"Bearer {registered.json()['access_token']}"}
    response = client.post("/api/v1/seller/ad-campaigns", headers=headers, json={
        "title": "Promosi produk", "product_id": 1, "slot_id": 1,
        "start_date": "2026-12-08", "end_date": "2026-12-10", "budget_idr": 0
    })
    assert response.status_code == 403


def test_public_ads_endpoint_returns_list(client):
    response = client.get("/api/v1/ads?placement=homepage")
    assert response.status_code == 200
    assert isinstance(response.json(), list)
