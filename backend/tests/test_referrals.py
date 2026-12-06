from fastapi.testclient import TestClient


def register(client: TestClient, email: str, referral_code: str | None = None):
    payload = {"email": email, "full_name": "Referral Tester", "password": "strong-password-123"}
    if referral_code:
        payload["referral_code"] = referral_code
    response = client.post("/api/v1/auth/register", json=payload)
    assert response.status_code == 201
    return response.json()


def auth(token: str):
    return {"Authorization": f"Bearer {token}"}


def test_new_user_receives_referral_code(client: TestClient):
    user = register(client, "referrer@example.com")
    profile = client.get("/api/v1/referrals/me", headers=auth(user["access_token"]))
    assert profile.status_code == 200
    assert profile.json()["code"].startswith("MAI")
    assert profile.json()["referral_count"] == 0


def test_signup_records_referral_attribution(client: TestClient):
    referrer = register(client, "referrer-two@example.com")
    profile = client.get("/api/v1/referrals/me", headers=auth(referrer["access_token"])).json()
    referred = register(client, "referred@example.com", profile["code"])
    referrals = client.get("/api/v1/referrals/me/referrals", headers=auth(referrer["access_token"]))
    assert referrals.status_code == 200
    assert len(referrals.json()) == 1
    assert referrals.json()[0]["referred_user_id"] == referred["user"]["id"]


def test_signup_rejects_invalid_referral_code(client: TestClient):
    response = client.post(
        "/api/v1/auth/register",
        json={"email": "invalid-referral@example.com", "full_name": "Referral Tester",
              "password": "strong-password-123", "referral_code": "NOTREAL"},
    )
    assert response.status_code == 422


def test_referrals_requires_authentication(client: TestClient):
    assert client.get("/api/v1/referrals/me").status_code == 401
