from fastapi.testclient import TestClient

from app.db import get_db
from app.main import app
from app.models import Order, SellerOrder, Store, User
from app.reward_models import BuyerPointLedgerEntry


def test_rewards_balance_and_ledger_are_private(client: TestClient):
    registered = client.post("/api/v1/auth/register", json={
        "email": "rewards-buyer@example.com", "full_name": "Rewards Buyer",
        "password": "strong-password-123",
    })
    headers = {"Authorization": f"Bearer {registered.json()['access_token']}"}
    response = client.get("/api/v1/rewards/me", headers=headers)
    assert response.status_code == 200
    assert response.json()["balance_points"] == 0
    assert response.json()["entries"] == []
    assert client.get("/api/v1/rewards/me").status_code == 401


def test_paid_delivery_confirmation_awards_points_once(client: TestClient):
    registered = client.post("/api/v1/auth/register", json={
        "email": "rewards-complete@example.com", "full_name": "Rewards Complete",
        "password": "strong-password-123",
    })
    buyer_id = registered.json()["user"]["id"]
    headers = {"Authorization": f"Bearer {registered.json()['access_token']}"}
    gen = app.dependency_overrides[get_db]()
    db = next(gen)
    try:
        store = Store(owner_user_id=buyer_id, name="Reward Store", slug="reward-store", status="active")
        db.add(store)
        db.flush()
        order = Order(user_id=buyer_id, order_number="MAI-REWARD-ORDER", status="shipped",
                      payment_status="paid", payment_method="bank_transfer",
                      total_amount_idr=125000, shipping_address="Bandung, Jawa Barat")
        db.add(order)
        db.flush()
        seller_order = SellerOrder(order_id=order.id, store_id=store.id, status="shipped",
                                   total_amount_idr=125000)
        db.add(seller_order)
        db.commit()
        order_number = order.order_number
    finally:
        gen.close()

    completed = client.post(f"/api/v1/orders/{order_number}/confirm-delivery", headers=headers)
    assert completed.status_code == 200
    assert completed.json()["status"] == "completed"
    rewards = client.get("/api/v1/rewards/me", headers=headers)
    assert rewards.json()["balance_points"] == 125
    assert len(rewards.json()["entries"]) == 1
    repeated = client.post(f"/api/v1/orders/{order_number}/confirm-delivery", headers=headers)
    assert repeated.status_code == 409
    assert client.get("/api/v1/rewards/me", headers=headers).json()["balance_points"] == 125
