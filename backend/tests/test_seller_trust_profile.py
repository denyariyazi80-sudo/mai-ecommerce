def test_public_seller_trust_profile_returns_not_found_for_unknown_store(client):
    response = client.get("/api/v1/stores/999999/trust-profile")
    assert response.status_code == 404
    assert response.json()["detail"] == "Store not found"
