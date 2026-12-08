from fastapi.testclient import TestClient

from app.main import app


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



def test_buyer_can_cancel_unpaid_pending_order_and_stock_is_restored(client: TestClient):
    from app.db import get_db
    from app.models import Product, Store

    registered = client.post("/api/v1/auth/register", json={
        "email": "cancel-order@example.com", "full_name": "Cancel Buyer",
        "password": "strong-password-123",
    })
    token = registered.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    db_generator = app.dependency_overrides[get_db]()
    db = next(db_generator)
    try:
        store = Store(owner_user_id=registered.json()["user"]["id"], name="Toko Uji", slug="toko-uji-cancel", status="active")
        db.add(store)
        db.flush()
        product = Product(store_id=store.id, name="Produk Uji", slug="produk-uji-cancel", price_idr=25000, stock_quantity=8, status="active")
        db.add(product)
        db.commit()
        product_id = product.id
    finally:
        db_generator.close()

    added = client.post("/api/v1/cart/items", headers=headers, json={"product_id": product_id, "quantity": 2})
    assert added.status_code == 201
    checkout = client.post("/api/v1/checkout", headers=headers, json={"shipping_address": "Jl. Uji Nomor 10, Bandung"})
    assert checkout.status_code == 201
    order_number = checkout.json()["order_number"]

    cancelled = client.post(f"/api/v1/orders/{order_number}/cancel", headers=headers)
    assert cancelled.status_code == 200
    assert cancelled.json()["status"] == "cancelled"

    db_generator = app.dependency_overrides[get_db]()
    db = next(db_generator)
    try:
        assert db.get(Product, product_id).stock_quantity == 8
    finally:
        db_generator.close()

    history = client.get(f"/api/v1/orders/{order_number}/history", headers=headers)
    assert history.status_code == 200
    assert [item["to_status"] for item in history.json()] == ["pending", "cancelled"]


def test_buyer_cannot_cancel_order_after_processing_started(client: TestClient):
    from app.db import get_db
    from app.models import Product, SellerOrder, Store

    registered = client.post("/api/v1/auth/register", json={
        "email": "cancel-processing@example.com", "full_name": "Cancel Processing",
        "password": "strong-password-123",
    })
    token = registered.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    db_generator = app.dependency_overrides[get_db]()
    db = next(db_generator)
    try:
        store = Store(owner_user_id=registered.json()["user"]["id"], name="Toko Uji", slug="toko-uji-processing", status="active")
        db.add(store)
        db.flush()
        product = Product(store_id=store.id, name="Produk Uji", slug="produk-uji-processing", price_idr=25000, stock_quantity=8, status="active")
        db.add(product)
        db.commit()
        product_id = product.id
    finally:
        db_generator.close()

    client.post("/api/v1/cart/items", headers=headers, json={"product_id": product_id, "quantity": 1})
    order = client.post("/api/v1/checkout", headers=headers, json={"shipping_address": "Jl. Uji Nomor 10, Bandung"}).json()
    db_generator = app.dependency_overrides[get_db]()
    db = next(db_generator)
    try:
        seller_order = db.query(SellerOrder).first()
        seller_order.status = "processing"
        db.commit()
    finally:
        db_generator.close()

    response = client.post(f"/api/v1/orders/{order['order_number']}/cancel", headers=headers)
    assert response.status_code == 409


def test_checkout_uses_only_buyers_own_saved_address(client: TestClient):
    registered = client.post("/api/v1/auth/register", json={
        "email": "saved-address-checkout@example.com", "full_name": "Address Buyer",
        "password": "strong-password-123",
    })
    token = registered.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    address = client.post("/api/v1/addresses", headers=headers, json={
        "recipient_name": "Penerima Uji", "phone": "081234567890",
        "label": "Rumah", "province": "Jawa Barat", "city": "Bandung",
        "district": "Coblong", "postal_code": "40132",
        "address_line": "Jl. Dago No. 10",
    })
    assert address.status_code == 201
    assert address.json()["is_default"] is True

    invalid = client.post("/api/v1/checkout", headers=headers, json={"address_id": 99999})
    assert invalid.status_code == 409  # Cart is empty before address resolution.

    from app.db import get_db
    from app.models import Product, Store
    db_generator = app.dependency_overrides[get_db]()
    db = next(db_generator)
    try:
        store = Store(owner_user_id=registered.json()["user"]["id"], name="Toko Alamat", slug="toko-alamat-checkout", status="active")
        db.add(store)
        db.flush()
        product = Product(store_id=store.id, name="Produk Alamat", slug="produk-alamat-checkout", price_idr=30000, stock_quantity=4, status="active")
        db.add(product)
        db.commit()
        product_id = product.id
    finally:
        db_generator.close()

    assert client.post("/api/v1/cart/items", headers=headers, json={"product_id": product_id, "quantity": 1}).status_code == 201
    checkout = client.post("/api/v1/checkout", headers=headers, json={"address_id": address.json()["id"]})
    assert checkout.status_code == 201
    shipping = checkout.json()["shipping_address"]
    assert "Penerima Uji" in shipping and "Jl. Dago No. 10" in shipping and "40132" in shipping


def test_checkout_requires_saved_or_manual_address(client: TestClient):
    response = client.post("/api/v1/checkout", json={})
    assert response.status_code == 401


def test_buyer_can_confirm_delivery_only_after_seller_ships(client: TestClient):
    from app.db import get_db
    from app.models import Product, Store, User, SellerOrder

    buyer = client.post("/api/v1/auth/register", json={
        "email": "delivery-confirm-buyer@example.com", "full_name": "Delivery Buyer",
        "password": "strong-password-123",
    }).json()
    seller = client.post("/api/v1/auth/register", json={
        "email": "delivery-confirm-seller@example.com", "full_name": "Delivery Seller",
        "password": "strong-password-123",
    }).json()
    generator = app.dependency_overrides[get_db]()
    db = next(generator)
    try:
        seller_user = db.get(User, seller["user"]["id"])
        seller_user.role = "seller"
        store = Store(owner_user_id=seller_user.id, name="Toko Delivery", slug="toko-delivery-confirm", status="active")
        db.add(store)
        db.flush()
        product = Product(store_id=store.id, name="Produk Delivery", slug="produk-delivery-confirm",
                          price_idr=25000, stock_quantity=5, status="active")
        db.add(product)
        db.commit()
        product_id = product.id
    finally:
        generator.close()

    buyer_headers = {"Authorization": f"Bearer {buyer['access_token']}"}
    seller_headers = {"Authorization": f"Bearer {seller['access_token']}"}
    assert client.post("/api/v1/cart/items", headers=buyer_headers,
                       json={"product_id": product_id, "quantity": 1}).status_code == 201
    order = client.post("/api/v1/checkout", headers=buyer_headers,
                        json={"shipping_address": "Jl. Delivery No. 1, Bandung", "payment_method": "cod"}).json()
    seller_order = client.get("/api/v1/seller/orders", headers=seller_headers).json()[0]
    premature = client.post(f"/api/v1/orders/{order['order_number']}/confirm-delivery", headers=buyer_headers)
    assert premature.status_code == 409

    assert client.patch(f"/api/v1/seller/orders/{seller_order['seller_order_id']}/status",
                        headers=seller_headers, json={"status": "processing"}).status_code == 200
    assert client.patch(f"/api/v1/seller/orders/{seller_order['seller_order_id']}/shipment",
                        headers=seller_headers, json={"courier_name": "JNE", "tracking_number": "JNE123456"}).status_code == 200
    assert client.patch(f"/api/v1/seller/orders/{seller_order['seller_order_id']}/status",
                        headers=seller_headers, json={"status": "shipped"}).status_code == 200

    confirmed = client.post(f"/api/v1/orders/{order['order_number']}/confirm-delivery", headers=buyer_headers)
    assert confirmed.status_code == 200
    assert confirmed.json()["status"] == "completed"
    assert confirmed.json()["payment_status"] == "unpaid"

    # A COD remittance can be verified after delivery confirmation. Settlement
    # must then release seller proceeds, affiliate commissions and buyer points.
    admin = client.post("/api/v1/auth/register", json={
        "email": "delivery-confirm-admin@example.com", "full_name": "COD Admin",
        "password": "strong-password-123",
    }).json()
    generator = app.dependency_overrides[get_db]()
    db = next(generator)
    try:
        db.get(User, admin["user"]["id"]).role = "admin"
        db.commit()
    finally:
        generator.close()
    admin_headers = {"Authorization": f"Bearer {admin['access_token']}"}

    remittance = client.post(
        f"/api/v1/seller/orders/{seller_order['seller_order_id']}/cod-remittance",
        headers=seller_headers,
        json={"courier_reference": "KURIR-SETOR-001"},
    )
    assert remittance.status_code == 201
    reviewed = client.post(
        f"/api/v1/admin/cod-remittances/{remittance.json()['id']}/review",
        headers=admin_headers,
        json={"action": "verify", "note": "Setoran kurir telah diterima"},
    )
    assert reviewed.status_code == 200
    assert reviewed.json()["payment_status"] == "paid"

    from app.reward_models import BuyerPointLedgerEntry
    generator = app.dependency_overrides[get_db]()
    db = next(generator)
    try:
        points = db.query(BuyerPointLedgerEntry).filter_by(
            user_id=buyer["user"]["id"], source_type="completed_order",
            source_id=str(db.query(__import__("app.models", fromlist=["Order"]).Order).filter_by(
                order_number=order["order_number"]
            ).one().id), entry_type="earned",
        ).one()
        assert points.points == order["total_amount_idr"] // 1000
    finally:
        generator.close()


def test_checkout_applies_redeemed_voucher_once_and_reduces_seller_settlement(client: TestClient):
    from app.db import get_db
    from app.models import Product, SellerOrder, Store
    from app.reward_campaign_models import BuyerVoucher, BuyerVoucherRedemption
    from app.reward_models import BuyerPointLedgerEntry

    registered = client.post("/api/v1/auth/register", json={
        "email": "checkout-voucher@example.com", "full_name": "Voucher Buyer",
        "password": "strong-password-123",
    }).json()
    headers = {"Authorization": f"Bearer {registered['access_token']}"}
    user_id = registered["user"]["id"]
    gen = app.dependency_overrides[get_db]()
    db = next(gen)
    try:
        db.add(BuyerPointLedgerEntry(user_id=user_id, points=100, entry_type="earned",
            source_type="voucher_test", source_id="voucher-test-points", description="Test points"))
        voucher = BuyerVoucher(code="HEMAT10X", title="Diskon Rp10.000", points_cost=50,
            discount_type="fixed", discount_value=10000, min_spend_idr=30000,
            stock_quantity=2, is_active=True)
        store = Store(owner_user_id=user_id, name="Toko Voucher", slug="toko-voucher-test", status="active")
        db.add_all([voucher, store])
        db.flush()
        product = Product(store_id=store.id, name="Produk Voucher", slug="produk-voucher-test",
            price_idr=50000, stock_quantity=5, status="active")
        db.add(product)
        db.commit()
        voucher_id, product_id = voucher.id, product.id
    finally:
        gen.close()

    redeemed = client.post(f"/api/v1/rewards/vouchers/{voucher_id}/redeem", headers=headers)
    assert redeemed.status_code == 201
    code = redeemed.json()["redemption_code"]
    assert client.post("/api/v1/cart/items", headers=headers,
        json={"product_id": product_id, "quantity": 1}).status_code == 201

    checkout = client.post("/api/v1/checkout", headers=headers, json={
        "shipping_address": "Jl. Voucher No. 1, Bandung",
        "voucher_redemption_code": code,
    })
    assert checkout.status_code == 201
    body = checkout.json()
    assert body["subtotal_amount_idr"] == 50000
    assert body["discount_amount_idr"] == 10000
    assert body["total_amount_idr"] == 40000

    gen = app.dependency_overrides[get_db]()
    db = next(gen)
    try:
        redemption = db.query(BuyerVoucherRedemption).filter_by(redemption_code=code).one()
        seller_order = db.query(SellerOrder).one()
        assert redemption.status == "used"
        assert seller_order.total_amount_idr == 40000
    finally:
        gen.close()

    assert client.post("/api/v1/cart/items", headers=headers,
        json={"product_id": product_id, "quantity": 1}).status_code == 201
    repeated = client.post("/api/v1/checkout", headers=headers, json={
        "shipping_address": "Jl. Voucher No. 1, Bandung",
        "voucher_redemption_code": code,
    })
    assert repeated.status_code == 404


def test_checkout_rejects_voucher_below_minimum_spend(client: TestClient):
    from app.db import get_db
    from app.models import Product, Store
    from app.reward_campaign_models import BuyerVoucher, BuyerVoucherRedemption

    registered = client.post("/api/v1/auth/register", json={
        "email": "voucher-minimum@example.com", "full_name": "Voucher Minimum",
        "password": "strong-password-123",
    }).json()
    headers = {"Authorization": f"Bearer {registered['access_token']}"}
    gen = app.dependency_overrides[get_db]()
    db = next(gen)
    try:
        voucher = BuyerVoucher(code="MINIMUMX", title="Minimal belanja", points_cost=10,
            discount_type="fixed", discount_value=5000, min_spend_idr=100000,
            stock_quantity=1, is_active=True)
        store = Store(owner_user_id=registered["user"]["id"], name="Toko Minimum", slug="toko-voucher-minimum", status="active")
        db.add_all([voucher, store])
        db.flush()
        product = Product(store_id=store.id, name="Produk Murah", slug="produk-voucher-minimum",
            price_idr=20000, stock_quantity=2, status="active")
        db.add(product)
        db.commit()
        voucher_id, product_id = voucher.id, product.id
    finally:
        gen.close()
    # Seed a valid issued redemption without needing a points balance in this test.
    gen = app.dependency_overrides[get_db]()
    db = next(gen)
    try:
        db.add(BuyerVoucherRedemption(user_id=registered["user"]["id"], voucher_id=voucher_id,
            redemption_code="RV-ABCDEF123456", points_spent=10, status="issued"))
        db.commit()
    finally:
        gen.close()
    assert client.post("/api/v1/cart/items", headers=headers,
        json={"product_id": product_id, "quantity": 1}).status_code == 201
    response = client.post("/api/v1/checkout", headers=headers, json={
        "shipping_address": "Jl. Minimum No. 1, Bandung",
        "voucher_redemption_code": "RV-ABCDEF123456",
    })
    assert response.status_code == 409


def test_checkout_rejects_whitespace_only_manual_address(client: TestClient):
    registered = client.post("/api/v1/auth/register", json={
        "email": "blank-address@example.com",
        "full_name": "Blank Address Buyer",
        "password": "strong-password-123",
    })
    token = registered.json()["access_token"]
    response = client.post(
        "/api/v1/checkout",
        headers={"Authorization": f"Bearer {token}"},
        json={"shipping_address": "           "},
    )
    assert response.status_code == 422


def test_repeated_checkout_does_not_create_a_second_order(client: TestClient):
    from app.db import get_db
    from app.models import Order, Product, Store

    registered = client.post("/api/v1/auth/register", json={
        "email": "repeat-checkout@example.com",
        "full_name": "Repeat Checkout Buyer",
        "password": "strong-password-123",
    }).json()
    headers = {"Authorization": f"Bearer {registered['access_token']}"}

    generator = app.dependency_overrides[get_db]()
    db = next(generator)
    try:
        store = Store(owner_user_id=registered["user"]["id"], name="Toko Repeat",
                      slug="toko-repeat-checkout", status="active")
        db.add(store)
        db.flush()
        product = Product(store_id=store.id, name="Produk Repeat",
                          slug="produk-repeat-checkout", price_idr=25000,
                          stock_quantity=5, status="active")
        db.add(product)
        db.commit()
        product_id = product.id
    finally:
        generator.close()

    assert client.post("/api/v1/cart/items", headers=headers,
                       json={"product_id": product_id, "quantity": 1}).status_code == 201
    first = client.post("/api/v1/checkout", headers=headers,
                        json={"shipping_address": "Jl. Repeat No. 1, Bandung"})
    assert first.status_code == 201

    second = client.post("/api/v1/checkout", headers=headers,
                         json={"shipping_address": "Jl. Repeat No. 1, Bandung"})
    assert second.status_code == 409
    assert second.json()["detail"] == "Cart is empty"

    generator = app.dependency_overrides[get_db]()
    db = next(generator)
    try:
        assert db.query(Order).filter_by(user_id=registered["user"]["id"]).count() == 1
        assert db.get(Product, product_id).stock_quantity == 4
    finally:
        generator.close()
