def test_public_external_ad_slots_endpoint(client):
    response = client.get("/api/v1/external-ad-slots")
    assert response.status_code == 200
    assert isinstance(response.json(), list)
    slots = response.json()
    assert len(slots) >= 4
    assert {slot["code"] for slot in slots} >= {
        "external_homepage_banner",
        "external_homepage_strip",
        "external_category_banner",
        "external_campaign_feature",
    }


def test_external_ad_request_rejects_unknown_slot(client):
    response = client.post("/api/v1/external-ad-requests", json={
        "slot_id": 9999,
        "company_name": "Contoh Brand",
        "contact_name": "PIC",
        "email": "pic@example.com",
        "phone": "08123456789",
        "campaign_title": "Kampanye",
        "creative_url": "https://example.com/banner.png",
        "target_url": "https://example.com",
        "start_date": "2027-01-10",
        "end_date": "2027-01-12",
    })
    assert response.status_code == 404


def test_buyer_cannot_access_external_administration(client):
    registered = client.post("/api/v1/auth/register", json={
        "email": "external-ads-buyer@example.com",
        "full_name": "External Ads Buyer",
        "password": "strong-password-123",
    })
    headers = {"Authorization": f"Bearer {registered.json()['access_token']}"}
    response = client.get("/api/v1/admin/external-ad-requests", headers=headers)
    assert response.status_code == 403


def test_live_external_ads_only_accept_known_placements(client):
    response = client.get("/api/v1/external-ads?placement=unknown")
    assert response.status_code == 422
