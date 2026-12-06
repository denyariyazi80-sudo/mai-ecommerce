from fastapi.testclient import TestClient

from app.api.fee_policy import calculate_marketplace_fee


def test_fee_calculation_uses_basis_points_and_rounds_to_rupiah():
    assert calculate_marketplace_fee(100_000, 100) == 1_000
    assert calculate_marketplace_fee(50_000, 100) == 500
    assert calculate_marketplace_fee(99, 100) == 1
    assert calculate_marketplace_fee(100_000, 0) == 0


def test_public_fee_policy_defaults_to_one_percent(client: TestClient):
    response = client.get("/api/v1/fee-policy")
    assert response.status_code == 200
    assert response.json()["fee_rate_bps"] == 100
    assert response.json()["fee_percent"] == 1
    assert response.json()["withdrawal_minimum_idr"] == 25_000
    assert response.json()["payout_anytime"] is True


def test_fee_preview_returns_seller_net_before_other_costs(client: TestClient):
    response = client.post(
        "/api/v1/fee-policy/preview",
        json={"merchandise_subtotal_idr": 100_000},
    )
    assert response.status_code == 200
    assert response.json()["marketplace_fee_idr"] == 1_000
    assert response.json()["seller_net_before_other_costs_idr"] == 99_000


def test_fee_preview_rejects_zero_subtotal(client: TestClient):
    response = client.post(
        "/api/v1/fee-policy/preview",
        json={"merchandise_subtotal_idr": 0},
    )
    assert response.status_code == 422
