from fastapi.testclient import TestClient

from app.db import get_db
from app.main import app
from app.reward_campaign_models import BuyerMission, BuyerVoucher
from app.reward_models import BuyerPointLedgerEntry


def _buyer(client: TestClient, email: str):
    response = client.post("/api/v1/auth/register", json={
        "email": email, "full_name": "Reward Buyer", "password": "strong-password-123",
    })
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def test_daily_mission_can_only_be_claimed_once_per_day(client: TestClient):
    headers = _buyer(client, "mission-buyer@example.com")
    gen = app.dependency_overrides[get_db]()
    db = next(gen)
    try:
        mission = BuyerMission(title="Check-in Harian", description="Kunjungi RAMEIN", mission_type="daily_checkin", reward_points=10)
        db.add(mission)
        db.commit()
        mission_id = mission.id
    finally:
        gen.close()

    first = client.post(f"/api/v1/rewards/missions/{mission_id}/claim", headers=headers)
    assert first.status_code == 200
    assert first.json()["points_awarded"] == 10
    second = client.post(f"/api/v1/rewards/missions/{mission_id}/claim", headers=headers)
    assert second.status_code == 409
    assert client.get("/api/v1/rewards/me", headers=headers).json()["balance_points"] == 10


def test_voucher_redemption_debits_points_and_is_single_use(client: TestClient):
    headers = _buyer(client, "voucher-buyer@example.com")
    gen = app.dependency_overrides[get_db]()
    db = next(gen)
    try:
        user_id = int(client.get("/api/v1/auth/me", headers=headers).json()["id"])
        db.add(BuyerPointLedgerEntry(
            user_id=user_id, points=100, entry_type="earned",
            source_type="test_seed", source_id="seed-100", description="Test points",
        ))
        voucher = BuyerVoucher(
            code="HEMAT10", title="Diskon Rp10.000", points_cost=50,
            discount_type="fixed", discount_value=10000, min_spend_idr=50000,
            stock_quantity=1, is_active=True,
        )
        db.add(voucher)
        db.commit()
        voucher_id = voucher.id
    finally:
        gen.close()

    redeemed = client.post(f"/api/v1/rewards/vouchers/{voucher_id}/redeem", headers=headers)
    assert redeemed.status_code == 201
    assert redeemed.json()["points_spent"] == 50
    assert redeemed.json()["balance_points"] == 50
    repeated = client.post(f"/api/v1/rewards/vouchers/{voucher_id}/redeem", headers=headers)
    assert repeated.status_code == 409
    vouchers = client.get("/api/v1/rewards/vouchers", headers=headers).json()
    assert vouchers == []


def test_non_admin_cannot_create_reward_campaigns(client: TestClient):
    headers = _buyer(client, "mission-admin-guard@example.com")
    response = client.post("/api/v1/rewards/admin/missions", headers=headers, json={
        "title": "Daily checkin", "mission_type": "daily_checkin", "reward_points": 10,
    })
    assert response.status_code == 403
