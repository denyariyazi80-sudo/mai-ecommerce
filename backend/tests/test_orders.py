from fastapi.testclient import TestClient


def test_cart_requires_authentication(client: TestClient):
    response = client.get("/api/v1/cart")
    assert response.status_code == 401


def test_checkout_requires_authentication(client: TestClient):
    response = client.post(
        "/api/v1/checkout",
        json={"shipping_address": "Jl. Contoh No. 10, Bandung"},
    )
    assert response.status_code == 401


def test_authenticated_buyer_cannot_checkout_empty_cart(client: TestClient):
    registered = client.post(
        "/api/v1/auth/register",
        json={
            "email": "empty-cart@example.com",
            "full_name": "Empty Cart Buyer",
            "password": "strong-password-123",
        },
    )
    token = registered.json()["access_token"]
    response = client.post(
        "/api/v1/checkout",
        headers={"Authorization": f"Bearer {token}"},
        json={"shipping_address": "Jl. Contoh No. 10, Bandung"},
    )
    assert response.status_code == 409
    assert response.json()["detail"] == "Cart is empty"


def test_authenticated_buyer_can_view_empty_cart(client: TestClient):
    registered = client.post(
        "/api/v1/auth/register",
        json={
            "email": "view-cart@example.com",
            "full_name": "Cart Buyer",
            "password": "strong-password-123",
        },
    )
    token = registered.json()["access_token"]
    response = client.get(
        "/api/v1/cart",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 200
    assert response.json() == {
        "items": [],
        "total_quantity": 0,
        "total_amount_idr": 0,
    }


def test_checkout_rejects_unsupported_payment_method(client: TestClient):
    registered = client.post(
        "/api/v1/auth/register",
        json={
            "email": "invalid-payment@example.com",
            "full_name": "Payment Method Buyer",
            "password": "strong-password-123",
        },
    )
    token = registered.json()["access_token"]
    response = client.post(
        "/api/v1/checkout",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "shipping_address": "Jl. Contoh No. 10, Bandung",
            "payment_method": "crypto",
        },
    )
    assert response.status_code == 422


def test_checkout_defaults_to_bank_transfer(client: TestClient):
    from app.schemas import CheckoutRequest

    payload = CheckoutRequest(shipping_address="Jl. Contoh No. 10, Bandung")
    assert payload.payment_method == "bank_transfer"
