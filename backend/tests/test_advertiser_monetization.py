def _register(client, email):
    response = client.post("/api/v1/auth/register", json={
        "email": email, "full_name": "Advertiser Test", "password": "strong-password-123"
    })
    assert response.status_code == 201
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def test_advertiser_profile_can_be_submitted_for_review(client):
    headers = _register(client, "advertiser-profile@example.com")
    response = client.post("/api/v1/advertiser/profile", headers=headers, json={
        "business_name": "Brand Test", "contact_name": "Contact Test", "phone": "081234567890",
        "website_url": "https://example.com"
    })
    assert response.status_code == 201
    assert response.json()["status"] == "pending_review"
    fetched = client.get("/api/v1/advertiser/profile", headers=headers)
    assert fetched.status_code == 200
    assert fetched.json()["business_name"] == "Brand Test"


def test_advertiser_campaign_requires_approved_profile(client):
    headers = _register(client, "advertiser-pending@example.com")
    client.post("/api/v1/advertiser/profile", headers=headers, json={
        "business_name": "Brand Test", "contact_name": "Contact Test", "phone": "081234567890"
    })
    response = client.post("/api/v1/advertiser/ad-campaigns", headers=headers, json={
        "title": "Campaign Test", "slot_id": 1, "creative_url": "https://example.com/ad.jpg",
        "destination_url": "https://example.com", "start_date": "2027-01-01", "end_date": "2027-01-02"
    })
    assert response.status_code == 403


def test_advertiser_admin_endpoints_reject_buyer(client):
    headers = _register(client, "advertiser-not-admin@example.com")
    assert client.get("/api/v1/admin/advertiser-campaigns", headers=headers).status_code == 403
    assert client.get("/api/v1/admin/advertising-revenue", headers=headers).status_code == 403


def test_public_external_ad_endpoint_returns_list(client):
    response = client.get("/api/v1/advertiser/ads?placement=homepage")
    assert response.status_code == 200
    assert isinstance(response.json(), list)
