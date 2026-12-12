from fastapi.testclient import TestClient

from app.db import get_db
from app.main import app
from app.models import User


def register(client: TestClient, email: str) -> str:
    response = client.post(
        "/api/v1/auth/register",
        json={"email": email, "full_name": "Payment Ops Test", "password": "strong-password-123"},
    )
    assert response.status_code == 201
    return response.json()["access_token"]


def set_role(email: str, role: str) -> None:
    generator = app.dependency_overrides[get_db]()
    db = next(generator)
    user = db.query(User).filter(User.email == email).one()
    user.role = role
    db.commit()
    try:
        next(generator)
    except StopIteration:
        pass


def test_payment_operations_dashboard_is_admin_only_and_read_only(client: TestClient):
    seller_email = "payment-ops-seller@example.com"
    seller_token = register(client, seller_email)
    set_role(seller_email, "seller")

    forbidden = client.get(
        "/api/v1/admin/payment-operations",
        headers={"Authorization": f"Bearer {seller_token}"},
    )
    assert forbidden.status_code == 403

    admin_email = "payment-ops-admin@example.com"
    admin_token = register(client, admin_email)
    set_role(admin_email, "admin")

    response = client.get(
        "/api/v1/admin/payment-operations",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["provider"] == "midtrans"
    assert data["settlement_model"] == "held_until_paid_and_completed"
    assert data["external_escrow_enabled"] is False
    assert data["ledger"]["held"]["entry_count"] == 0
    assert data["seller_wallets"]["pending_balance_idr"] == 0
    assert data["manual_review"]["bank_transfer"]["pending_count"] == 0
    assert data["manual_review"]["cod_remittance"]["pending_count"] == 0
